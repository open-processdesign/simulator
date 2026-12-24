import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent, type MouseEvent } from "react";
import { PanelLeft, PanelRight, Maximize2, Network, X } from "lucide-react";
import { PhoneTools } from "./PhoneTools";
import { PanelGrip } from "./PanelGrip";
import { QuickFind } from "./QuickFind";
import { arrange } from "./arrange";
import { STEPS } from "@/steps";
import {
  Background, ViewportPortal, MiniMap, Controls, MarkerType, ReactFlow, ReactFlowProvider, useReactFlow,
  type Connection, type Edge, type NodeChangeset, type EdgeChangeset,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useTranslation } from "react-i18next";
import { ClipboardPaste, Copy, CopyPlus, Gauge, Grid3x3, Layers, ListChecks, Maximize, Plus, Redo2, Settings2, Shapes, StickyNote, SquareDashedMousePointer, Trash2, Undo2 } from "lucide-react";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { canConnect, defaultPosition } from "@/state/flowsheet";
import { copyUnits, pasteUnits, type Clip } from "@/state/clipboard";
import { nextId } from "@/state/flowsheet";
import { commandKey } from "@/lib/shortcuts";
import { cn } from "@/lib/utils";
import { DRAG_TYPE } from "./Palette";
import { Dock } from "./Dock";
import { ContextMenu, type MenuItem, type MenuState } from "./ContextMenu";
import { Explorer } from "./Explorer";
import { RightPanel, type RightTab } from "./RightPanel";
import { setCanvas, useCanvas, type CanvasActions } from "@/state/canvas";
import { useCompact, usePhone } from "@/lib/useCompact";
import { SettingsWindow } from "./SettingsWindow";
import { symbolDef, symbolKey } from "./icons";
import { boxesOf, type Box } from "./route";
import { Obstacles, StreamEdge, type StreamEdgeType } from "./StreamEdge";
import { TitleBlock } from "./TitleBlock";
import { goalFor } from "@/goals/goals";
import { GoalGallery } from "@/goals/DesignGoals";
import { SidePanel } from "./SidePanel";
import { useSelection, type SettingsTab } from "@/state/SelectionProvider";
import { useRun } from "@/state/RunProvider";
import { DEFAULT_WORKSPACE, setWorkspace, useWorkspace } from "@/state/workspace";
import { formatNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import type { Stream } from "@/opd/types";
import { unitDef } from "./catalog";
import { UnitNode, type UnitNodeType } from "./UnitNode";
import { InstrumentNode, NODE_PREFIX, type InstrumentNodeType } from "@/pid/InstrumentNode";
import { DrawingPanel } from "@/drawing/DrawingPanel";
import { GRIP, NOTE_PREFIX, NoteNode, type NoteNodeType } from "@/drawing/NoteNode";
import { NoteLine } from "@/drawing/NoteShapes";
import { addNote, drawingOf, editNote, fixedLayer, layerOf, removeNote, targetPoint, type NoteKind } from "@/drawing/model";
import { PidPanel } from "@/pid/PidPanel";
import { pipesOf, tapsOfUnits } from "@/pid/pipes";
import { BUBBLE } from "@/pid/symbols";
import { anchor, pidOf, reading, removeItem } from "@/pid/model";
import { symbolHeight } from "./icons";
import { unitStatus, useIssues } from "./useIssues";

type AnyNode = UnitNodeType | InstrumentNodeType | NoteNodeType;
const NODE_TYPES = { unit: UnitNode, instrument: InstrumentNode, note: NoteNode };
const EDGE_TYPES = { stream: StreamEdge };

/** Stream colour by phase after a run (DESIGN_SYSTEM.md: meaningful colour only). */
function phaseColor(state: { vapor_fraction?: { value: number }; molar_flow?: { value: number } } | undefined): string {
  if (!state?.vapor_fraction || !state.molar_flow?.value) return "var(--opd-text-muted)";
  const vf = state.vapor_fraction.value;
  return vf >= 1 - 1e-9 ? "var(--opd-phase-vapor)" : vf <= 1e-9 ? "var(--opd-phase-liquid)" : "var(--opd-phase-mixed)";
}

/** Copied units; kept outside the view, so they survive a change of view or process. */
let clipboard: Clip | null = null;
let pastes = 0;
const PASTE_STEP = 40;
/** One array for every render: with a new one React Flow loses track of the keys that are down. */
const DELETE_KEYS = ["Delete", "Backspace"];

/** Step 3: palette | canvas | side panel (DESIGN_SYSTEM.md → Layout). State = OPD document. */
export function FlowsheetPage() {
  return (
    <ReactFlowProvider>
      <FlowsheetEditor />
    </ReactFlowProvider>
  );
}

function FlowsheetEditor() {
  const { t, i18n } = useTranslation();
  const { overlays, grid, snap, map, rightWidth, navOpen, dockOpen, drawing } = useWorkspace();
  const pidMode = drawing === "pid";
  // The instrument or valve picked in the P&ID mode; a unit or stream is picked through `selection`.
  const [picked, setPicked] = useState<string | null>(null);
  // The pane with layers and notes, and the note picked on the drawing.
  const [sheet, setSheet] = useState(false);
  const [noted, setNoted] = useState<string | null>(null);
  const compact = useCompact();
  const phone = usePhone();
  const { focus: zen } = useCanvas();
  const setZen = (focus: boolean) => setCanvas({ focus });
  // The left pane belongs to the whole app; here it is only the drawer of a narrow window.
  const [left, showLeft] = useState(false);
  const [right, showRight] = useState(!compact);
  const [tab, setTab] = useState<RightTab>("palette");
  const [zoom, setZoom] = useState(1);
  const dismiss = () => { showLeft(false); showRight(false); };
  // A phone has no room for the properties beside the drawing; its tools show what is selected.
  const reveal = () => { if (phone) return; setZen(false); showRight(true); showLeft(false); };
  useEffect(() => { showLeft(false); showRight(!compact); }, [compact]);
  useEffect(() => {
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !document.querySelector("dialog[open]")) {
        setCanvas({ focus: false });
        if (compact) dismiss();
      }
    };
    window.addEventListener("keydown", escape);
    return () => window.removeEventListener("keydown", escape);
  }, [compact]);
  const units = useUnits();
  const lang = i18n.resolvedLanguage;
  const { doc, dispatch, undo, redo, readOnly: shared } = useFlowsheet();
  const readOnly = shared || !!doc.assignment; // structure is fixed in a shared view and in an assignment
  const issues = useIssues(doc);
  const flow = useReactFlow();
  const wrapper = useRef<HTMLDivElement>(null);
  const { selection, setSelection, settings, setSettings } = useSelection();
  const [menu, setMenu] = useState<MenuState | null>(null);
  const closeMenu = useCallback(() => setMenu(null), []);
  const closeSettings = useCallback(() => setSettings(null), [setSettings]);
  // Several units selected together, to copy, move or delete; the side panel shows one unit only.
  const [group, setGroup] = useState<string[]>([]);
  const localPick = useRef<string | null>(null);
  const select = useCallback((ids: string[]) => {
    localPick.current = ids.length === 1 ? ids[0] : null;
    setGroup(ids.length > 1 ? ids : []);
    setSelection(ids.length === 1 ? { kind: "unit", id: ids[0] } : null);
  }, [setSelection]);
  const { run, stale } = useRun();
  const results = run.state === "done" && !stale ? run.results : null;

  const open = useCallback((kind: "unit" | "stream", id: string, tab?: SettingsTab) => {
    setSelection({ kind, id });
    setSettings({ kind, id, tab });
  }, [setSelection, setSettings]);

  // React Flow keeps its own node/edge arrays (drag positions, selection, sizes);
  // they are rebuilt from the OPD document whenever the document changes.
  const [nodes, setNodes] = useState<UnitNodeType[]>([]);
  const [edges, setEdges] = useState<StreamEdgeType[]>([]);

  const [marks, setMarks] = useState<InstrumentNodeType[]>([]);
  const [notes, setNotes] = useState<NoteNodeType[]>([]);
  const drawingRecord = drawingOf(doc);
  const fixed = { equipment: fixedLayer(doc, "equipment"), pipes: fixedLayer(doc, "pipes"), instruments: fixedLayer(doc, "instruments"), notes: fixedLayer(doc, "notes") };
  const hidden = { equipment: !!layerOf(doc, "equipment").hidden, pipes: !!layerOf(doc, "pipes").hidden, instruments: !!layerOf(doc, "instruments").hidden, notes: !!layerOf(doc, "notes").hidden };

  const overlayValues = (id: string): string[] => {
    const state = results?.streams[id];
    if (!state) return [];
    return overlays.flatMap((name) => {
      const q = state[name];
      if (!q) return [];
      if (name === "vapor_fraction") return [`VF ${formatNumber(q.value, lang, 2)}`];
      const value = units.toDisplay(name, q.value);
      return [`${formatNumber(value, lang, Math.abs(value) >= 1000 ? 0 : 1)} ${units.unit(name)}`];
    });
  };

  useEffect(() => {
    setNodes((prev) =>
      doc.units.map((u, i) => {
        const old = prev.find((n) => n.id === u.id);
        return {
          ...(old ?? {}),
          id: u.id,
          type: "unit",
          position: doc.layout?.[u.id] ?? old?.position ?? defaultPosition(i),
          selected: !hidden.equipment && (selection ? selection.kind === "unit" && selection.id === u.id : group.includes(u.id)),
          selectable: !hidden.equipment, deletable: !fixed.equipment, ...(fixed.equipment ? { draggable: false } : { draggable: undefined }),
          // Kept in place while hidden, since the pipes need the places of the ports.
          style: hidden.equipment ? { visibility: "hidden" } : undefined,
          data: {
            unitType: u.type,
            symbol: symbolKey(u, results?.units[u.id], doc.layout?.[u.id]?.symbol),
            color: doc.layout?.[u.id]?.color,
            label: u.label,
            connected: doc.streams.flatMap((s) => [...(s.from.unit === u.id ? [s.from.port] : []), ...(s.to.unit === u.id ? [s.to.port] : [])]),
            status: results && unitStatus(u.id, doc, issues) === "ok" ? "solved" : unitStatus(u.id, doc, issues),
          },
        } as UnitNodeType;
      }),
    );
    setEdges((prev) =>
      doc.streams.map((s) => {
        const old = prev.find((e) => e.id === s.id);
        const active = selection?.kind === "stream" && selection.id === s.id;
        const stroke = active ? "var(--opd-accent)" : phaseColor(results?.streams[s.id]);
        return {
          ...(old ?? {}),
          id: s.id,
          source: s.from.unit,
          sourceHandle: s.from.port,
          target: s.to.unit,
          targetHandle: s.to.port,
          type: "stream",
          hidden: hidden.pipes, deletable: !fixed.pipes,
          data: { values: overlayValues(s.id), onSelect: () => setSelection({ kind: "stream", id: s.id }), onOpen: () => open("stream", s.id) },
          selected: active,
          style: { stroke, strokeWidth: active ? 2.5 : 1.75 },
          markerEnd: { type: MarkerType.ArrowClosed, width: 12, height: 12, color: stroke },
        };
      }),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `units` is rebuilt on each render; its set decides
  }, [doc, issues, results, selection, group, overlays, units.set, lang]);

  // Pipes go around the equipment (T274); a new list only when something moved or changed its drawing.
  const spaces = JSON.stringify(nodes.flatMap((n) => boxesOf({ id: n.id, type: n.data.unitType, label: n.data.label }, n.data.symbol, n.position)));
  const obstacles = useMemo(() => JSON.parse(spaces) as Box[], [spaces]);

  // ---- P&ID mode (T271): instruments are nodes of their own; pipes draw their valves and measuring points ----
  const place = (id: string) => doc.layout?.[id] ?? defaultPosition(doc.units.findIndex((u) => u.id === id));
  useEffect(() => {
    setMarks((prev) => (pidMode && !hidden.instruments ? pidOf(doc).instruments : []).map((instrument) => {
      const from = anchor(instrument.measures, doc, place);
      const read = reading(instrument, results?.streams);
      const value = read ? units.toDisplay(read.name, read.value) : 0;
      return {
        ...(prev.find((n) => n.id === NODE_PREFIX + instrument.id) ?? {}),
        id: NODE_PREFIX + instrument.id, type: "instrument",
        position: { x: from.x + instrument.at.x - BUBBLE / 2, y: from.y + instrument.at.y - BUBBLE / 2 },
        selected: picked === instrument.id, deletable: !fixed.instruments, draggable: fixed.instruments ? false : undefined,
        data: { instrument, ...(read ? { value: `${formatNumber(value, lang, Math.abs(value) >= 1000 ? 0 : 1)} ${units.unit(read.name)}` } : {}) },
      };
    }));
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `units` is rebuilt on each render; its set decides
  }, [doc, pidMode, picked, results, units.set, lang]);
  const pick = useCallback((id: string | null) => {
    setPicked(id);
    if (id) { setGroup([]); setSelection(null); if (phone) showRight(true); }
  }, [setSelection, phone]);
  useEffect(() => { if (selection || !pidMode) setPicked(null); }, [selection, pidMode]);

  const pidEdges = useMemo(() => {
    if (!pidMode) return edges;
    const valves = hidden.instruments ? [] : pidOf(doc).valves;
    const centres = marks.map(({ position, data }) => ({ ...data.instrument, centre: { x: position.x + BUBBLE / 2, y: position.y + BUBBLE / 2 } }));
    return edges.map((e) => {
      const own = valves.filter((v) => v.stream === e.id);
      const active = selection?.kind === "stream" && selection.id === e.id;
      const stroke = active ? "var(--opd-accent)" : "var(--opd-text)";
      return { ...e, style: { ...e.style, stroke }, markerEnd: { type: MarkerType.ArrowClosed, width: 12, height: 12, color: stroke }, data: { ...e.data!, values: [], pid: {
        valves: own, selected: picked, onSelect: pick,
        taps: centres.filter((i) => i.measures.kind === "stream" && i.measures.id === e.id).map((i) => ({ id: i.id, at: i.centre })),
        signals: centres.filter((i) => own.some((v) => v.id === i.valve)).map((i) => ({ id: i.id, valve: i.valve!, at: i.centre })),
      } } };
    });
  }, [pidMode, edges, marks, doc, picked, pick, selection]);
  const unitBox = (id: string) => {
    const node = nodes.find((n) => n.id === id);
    return node ? { ...node.position, height: symbolHeight(node.data.symbol ?? node.data.unitType) } : null;
  };
  const unitTaps = tapsOfUnits(marks.map(({ position, data }) => ({ instrument: data.instrument, at: { x: position.x + BUBBLE / 2, y: position.y + BUBBLE / 2 } })), unitBox);
  // ---- notes, callouts and dimensions (T278) ----
  const pickNote = useCallback((id: string | null) => {
    setNoted(id);
    if (id) { setSheet(true); showRight(true); }
  }, []);
  useEffect(() => {
    setNotes((prev) => (hidden.notes ? [] : drawingRecord.notes).flatMap((note) => (note.kind === "dimension" ? ["at", "to"] as const : [undefined]).map((end): NoteNodeType => {
      const id = NOTE_PREFIX + note.id + (end ? `:${end}` : "");
      const at = end === "to" ? note.to ?? note.at : note.at;
      return {
        ...(prev.find((n) => n.id === id) ?? {}), id, type: "note", data: { note, end }, selected: noted === note.id,
        position: end ? { x: at.x - GRIP / 2, y: at.y - GRIP / 2 } : at,
        deletable: !fixed.notes, draggable: fixed.notes ? false : undefined, connectable: false,
      };
    })));
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `fixed` and `hidden` come from the document
  }, [doc, noted]);
  const noteEnd = (n: NoteNodeType) => (n.data.end ? { x: n.position.x + GRIP / 2, y: n.position.y + GRIP / 2 } : n.position);
  // Only a callout at a stream needs the pipes; they follow the units while these are dragged.
  const routes = notes.some((n) => n.data.note.target?.kind === "stream")
    ? pipesOf(doc, (id) => nodes.find((n) => n.id === id)?.position ?? place(id)) : [];
  const noteLines = notes.filter((n) => n.data.end !== "to").flatMap((n) => {
    const { note } = n.data;
    const other = notes.find((e) => e.data.note.id === note.id && e.data.end === "to");
    const at = noteEnd(n);
    if (!note.target && !other) return [];
    return [{ note: { ...note, at, ...(other ? { to: noteEnd(other) } : {}) }, target: note.target ? targetPoint(note.target, at, routes, unitBox) : null }];
  });
  const dropNotes = (moved: NoteNodeType[]) => dispatch({ type: "set_drawing", drawing: moved.reduce((drawing, n) => {
    const { x, y } = noteEnd(n);
    return editNote(drawing, n.data.note.id, { [n.data.end ?? "at"]: { x: Math.round(x), y: Math.round(y) } });
  }, drawingRecord) });
  const createNote = (kind: NoteKind, at?: { x: number; y: number }) => {
    const rect = wrapper.current?.getBoundingClientRect();
    const middle = at ?? (rect ? flow.screenToFlowPosition({ x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 }) : { x: 200, y: 150 });
    const text = kind === "dimension" ? "" : t("drawing.new_text");
    const target = kind === "callout" && selection ? selection : undefined;
    const from = target && anchor(target, doc, place);
    // Notes added one after another do not cover each other.
    let spot = from ? { x: from.x + 110, y: from.y - 60 } : { x: middle.x, y: middle.y };
    while (drawingRecord.notes.some((n) => Math.abs(n.at.x - spot.x) < 20 && Math.abs(n.at.y - spot.y) < 20)) spot = { x: spot.x + 24, y: spot.y - 30 };
    const start = { x: Math.round(spot.x), y: Math.round(spot.y) };
    const next = addNote(drawingRecord, { kind, at: start, text, ...(target ? { target: { kind: target.kind, id: target.id } } : {}),
      ...(kind === "dimension" ? { to: { x: start.x + 120, y: start.y } } : {}) });
    dispatch({ type: "set_drawing", drawing: next.drawing });
    pickNote(next.id);
  };
  const dropInstrument = (node: InstrumentNodeType) => {
    const pid = pidOf(doc);
    const i = node.data.instrument;
    const from = anchor(i.measures, doc, place);
    const at = { x: Math.round(node.position.x + BUBBLE / 2 - from.x), y: Math.round(node.position.y + BUBBLE / 2 - from.y) };
    dispatch({ type: "set_pid", pid: { ...pid, instruments: pid.instruments.map((e) => (e.id === i.id ? { ...e, at } : e)) } });
  };

  const onNodesChange = useCallback((changes: NodeChangeset<AnyNode>) => {
    setNodes((n) => changes.applyTo(n) as UnitNodeType[]);
    setMarks((n) => changes.applyTo(n) as InstrumentNodeType[]);
    setNotes((n) => changes.applyTo(n) as NoteNodeType[]);
  }, []);
  const onEdgesChange = useCallback((changes: EdgeChangeset<StreamEdgeType>) => setEdges((e) => changes.applyTo(e)), []);

  const toEndpoints = (c: Connection | Edge) => ({
    from: { unit: c.source, port: c.sourceHandle ?? "" },
    to: { unit: c.target, port: c.targetHandle ?? "" },
  });

  const isValidConnection = useCallback(
    (c: Connection | Edge) => {
      const { from, to } = toEndpoints(c);
      return canConnect(doc, from, to);
    },
    [doc],
  );

  const addUnit = useCallback(
    (unitType: string, position?: { x: number; y: number }, link: { after?: { unit: string; port: string }; into?: string } = {}) => {
      let pos = position;
      if (!pos) {
        const rect = wrapper.current?.getBoundingClientRect();
        const center = rect ? flow.screenToFlowPosition({ x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 }) : { x: 200, y: 150 };
        const n = doc.units.length % 6;
        pos = { x: center.x - 48 + n * 24, y: center.y - 32 + n * 24 };
      }
      // The palette names a subtype as `type.subtype`.
      const [type, symbol] = unitType.split(".");
      const at = (v: number) => (snap ? Math.round(v / 16) * 16 : Math.round(v));
      dispatch({ type: "add_unit", unitType: type, symbol, x: at(pos.x), y: at(pos.y), ...link });
      return nextId(unitDef(type)?.prefix ?? "U", doc.units.map((u) => u.id));
    },
    [dispatch, doc.units, flow, snap],
  );

  const onDrop = (e: DragEvent) => {
    const unitType = e.dataTransfer.getData(DRAG_TYPE);
    if (!unitType) return;
    e.preventDefault();
    const p = flow.screenToFlowPosition({ x: e.clientX, y: e.clientY });
    addUnit(unitType, { x: p.x - 48, y: p.y - 32 });
  };

  const copy = useCallback((ids: string[]) => {
    const clip = copyUnits(doc, ids);
    if (clip) {
      clipboard = clip;
      pastes = 0;
    }
    return !!clip;
  }, [doc]);
  const paste = useCallback((clip: Clip | null, offset: number) => {
    if (!clip) return;
    const { ids } = pasteUnits(doc, clip, offset);
    dispatch({ type: "paste", clip, offset });
    select(ids);
  }, [doc, dispatch, select]);
  const duplicate = useCallback((ids: string[]) => paste(copyUnits(doc, ids), PASTE_STEP), [doc, paste]);
  const pasteClipboard = useCallback(() => paste(clipboard, PASTE_STEP * ++pastes), [paste]);

  useEffect(() => {
    if (readOnly) return;
    const onKey = (e: KeyboardEvent) => {
      const key = commandKey(e);
      if (e.shiftKey || (key !== "c" && key !== "v" && key !== "d")) return;
      const chosen = nodes.filter((n) => n.selected).map((n) => n.id);
      if (key === "v" ? !clipboard : !chosen.length) return;
      if (key === "c" && window.getSelection()?.toString()) return; // text on the page is copied as usual
      e.preventDefault();
      if (key === "c") copy(chosen);
      else if (key === "d") duplicate(chosen);
      else pasteClipboard();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [readOnly, nodes, copy, duplicate, pasteClipboard]);

  // ---- right-click menus (T169) ----
  /** The nearest spot at or below `at` that no other unit covers. */
  const freeSpot = (at: { x: number; y: number }) => {
    const spot = { ...at };
    while (doc.units.some((u) => Math.abs(place(u.id).x - spot.x) < 90 && Math.abs(place(u.id).y - spot.y) < 90)) spot.y += 100;
    return spot;
  };
  const openSheet = () => { setSheet(true); setZen(false); showRight(true); showLeft(false); };
  const show = (e: MouseEvent, title: string, items: MenuItem[]) => {
    e.preventDefault();
    // Opened from the keyboard, the event has no position of its own.
    const box = e.clientX || e.clientY ? null : (e.target as Element).getBoundingClientRect();
    setMenu({ x: box ? box.left : e.clientX, y: box ? box.bottom : e.clientY, title, items });
  };
  const remove = (ids: string[]) => {
    if (fixed.equipment) return;
    ids.forEach((id) => dispatch({ type: "remove_unit", id }));
    select([]);
  };

  const insert = (type: string, stream: Stream) => {
    const [a, b] = [place(stream.from.unit), place(stream.to.unit)];
    select([addUnit(type, freeSpot({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }), { into: stream.id })]);
  };

  /** The pane with the instruments; a phone has it closed until it is asked for. */
  const instruments: MenuItem[] = pidMode ? [{ label: t("pid.panel"), icon: Gauge, onSelect: () => { setZen(false); showRight(true); } }] : [];
  const unitMenu = (e: MouseEvent, id: string) => {
    const unit = doc.units.find((u) => u.id === id);
    if (!unit) return;
    const chosen = nodes.filter((n) => n.selected).map((n) => n.id);
    const ids = chosen.includes(id) ? chosen : [id];
    if (ids.length === 1) select(ids);
    const edit: MenuItem[] = [
      { label: t("menu.copy"), icon: Copy, keys: "Ctrl+C", disabled: readOnly, onSelect: () => copy(ids) },
      { label: t("menu.duplicate"), icon: CopyPlus, keys: "Ctrl+D", disabled: readOnly, onSelect: () => duplicate(ids) },
      "separator",
      { label: t("menu.delete"), icon: Trash2, keys: "Delete", danger: true, disabled: readOnly || fixed.equipment, onSelect: () => remove(ids) },
    ];
    if (ids.length > 1) return show(e, t("menu.units", { n: ids.length }), edit);
    const outlets = unitDef(unit.type)?.outlets ?? [];
    const ports = symbolDef(symbolKey(unit, undefined, doc.layout?.[id]?.symbol))?.ports;
    const after = outlets.map((port): MenuItem => {
      // An outlet in use keeps its target: the new unit goes in between.
      const used = doc.streams.find((s) => s.from.unit === id && s.from.port === port);
      return {
        label: outlets.length > 1 ? t("menu.add_to_port", { port: t(`flowsheet.ports.${port}`) }) : t("menu.add_after"),
        icon: Plus, disabled: readOnly, filter: used ? "through" : "inlet",
        onPick: (type) => {
          if (used) return insert(type, used);
          const side = ports?.[port]?.[0];
          const from = place(id);
          const at = freeSpot({ x: from.x + 160, y: from.y + (side === "top" ? -120 : side === "bottom" ? 120 : 0) });
          select([addUnit(type, at, { after: { unit: id, port } })]);
        },
      };
    });
    show(e, [id, unit.label || t(`units.${unit.type}`)].join(" · "), [
      { label: t("menu.settings"), icon: Settings2, keys: t("menu.double_click"), onSelect: () => open("unit", id) },
      { label: t("menu.results"), icon: ListChecks, disabled: !Object.keys(results?.units[id] ?? {}).length, onSelect: () => open("unit", id, "results") },
      { label: t("menu.drawing"), icon: Shapes, onSelect: () => open("unit", id, "drawing") },
      ...instruments,
      "separator",
      ...(after.length ? [...after, "separator" as const] : []),
      ...edit,
    ]);
  };

  const streamMenu = (e: MouseEvent, id: string) => {
    const stream = doc.streams.find((s) => s.id === id);
    if (!stream) return;
    setSelection({ kind: "stream", id });
    show(e, `${id} · ${stream.from.unit} → ${stream.to.unit}`, [
      { label: t("menu.settings"), icon: Settings2, keys: t("menu.double_click"), onSelect: () => open("stream", id) },
      { label: t("menu.results"), icon: ListChecks, disabled: !results?.streams[id], onSelect: () => open("stream", id, "results") },
      ...instruments,
      "separator",
      {
        label: t("menu.insert"), icon: Plus, disabled: readOnly, filter: "through",
        onPick: (type) => insert(type, stream),
      },
      "separator",
      { label: t("menu.delete_stream"), icon: Trash2, keys: "Delete", danger: true, disabled: readOnly || fixed.pipes,
        onSelect: () => { dispatch({ type: "remove_stream", id }); setSelection(null); } },
    ]);
  };

  const canvasMenu = (e: MouseEvent) => {
    const at = flow.screenToFlowPosition({ x: e.clientX, y: e.clientY });
    show(e, t("pages.flowsheet.title"), [
      { label: t("menu.add"), icon: Plus, disabled: readOnly, onPick: (type) => select([addUnit(type, { x: at.x - 48, y: at.y - 32 })]) },
      { label: t("drawing.add_note"), icon: StickyNote, disabled: readOnly || fixed.notes, onSelect: () => createNote("note", at) },
      { label: t("menu.paste"), icon: ClipboardPaste, keys: "Ctrl+V", disabled: readOnly || !clipboard, onSelect: pasteClipboard },
      { label: t("menu.select_all"), icon: SquareDashedMousePointer, disabled: !doc.units.length, onSelect: () => select(doc.units.map((u) => u.id)) },
      "separator",
      { label: t("menu.undo"), icon: Undo2, keys: "Ctrl+Z", disabled: shared, onSelect: undo },
      { label: t("menu.redo"), icon: Redo2, keys: "Ctrl+Y", disabled: shared, onSelect: redo },
      "separator",
      { label: t("menu.fit"), icon: Maximize, onSelect: () => void flow.fitView({ maxZoom: 1, padding: 0.12 }) },
      { label: t(pidMode ? "pid.pfd_long" : "pid.pid_long"), icon: Gauge, onSelect: () => setWorkspace({ drawing: pidMode ? "pfd" : "pid" }) },
      { label: t("drawing.panel"), icon: Layers, onSelect: () => openSheet() },
      { label: grid ? t("menu.grid_off") : t("menu.grid_on"), icon: Grid3x3, onSelect: () => setWorkspace({ grid: !grid }) },
    ]);
  };

  // An opened design goal shows its description, which is in the properties.
  const goal = goalFor(doc)?.id;
  useEffect(() => { if (goal) setTab("properties"); }, [goal]);
  useEffect(() => {
    setTab(selection ? "properties" : "palette");
    if (selection && (selection.kind !== "unit" || selection.id !== localPick.current)) reveal();
    localPick.current = null;
  }, [selection]);
  const inspect = (id: string) => {
    reveal();
    select([id]);
  };

  const moved = useRef(false);
  const margin = phone ? 0.24 : 0.12;
  const fit = () => { moved.current = false; void flow.fitView({ padding: phone ? margin : 0.16, maxZoom: 1.3 }); };
  // Another process, or a return to this view, is shown whole once its units have been measured.
  const measured = nodes.length === doc.units.length && nodes.every((n, i) => n.id === doc.units[i].id && n.measured?.width);
  const fitted = useRef<string | null>(null);
  useEffect(() => {
    if (!measured || fitted.current === doc.name || !nodes.length) return;
    fitted.current = doc.name;
    void flow.fitView({ maxZoom: 1, padding: margin });
  }, [measured, nodes.length, doc.name, flow]);
  // A phone starts with the drawing alone. Opening the table refits it, unless the user has moved it.
  const cleared = useRef(false);
  useEffect(() => {
    if (!phone) return;
    if (!cleared.current && dockOpen) return setWorkspace({ dockOpen: false });
    cleared.current = true;
    if (moved.current) return;
    const timer = setTimeout(() => void flow.fitView({ maxZoom: 1, padding: margin }), 60);
    return () => clearTimeout(timer);
  }, [phone, dockOpen]);
  const autoLayout = () => {
    if (readOnly || fixed.equipment) return;
    const points = arrange(doc);
    for (const point of points) dispatch({ type: "move_unit", ...point });
    const width = Math.max(...points.map(p => p.x)) + 160;
    const height = Math.max(...points.map(p => p.y)) + 160;
    void flow.fitBounds({ x: 0, y: 0, width, height }, { padding: 0.08 });
  };
  const toggleLeft = () => {
    setZen(false);
    if (compact) { showLeft(!left); showRight(false); } else setWorkspace({ navOpen: zen || !navOpen });
  };
  const toggleRight = () => { setZen(false); showRight(!right || zen); showLeft(false); };
  const empty = useMemo(() => doc.units.length === 0, [doc.units.length]);

  // The ribbon sits above every view, so it reaches the drawing through this record.
  const selected = selection?.kind === "unit" ? [selection.id] : group;
  const openSelected = (tab?: SettingsTab) => { if (selection) open(selection.kind, selection.id, tab); };
  const latest = useRef<CanvasActions>(null!);
  latest.current = {
    selected, canPaste: !!clipboard, sideOpen: right,
    settings: () => openSelected(), results: () => openSelected("results"), drawing: () => openSelected("drawing"),
    copy: () => { copy(selected); publish(); }, paste: pasteClipboard, duplicate: () => duplicate(selected),
    remove: () => {
      if (selection?.kind === "stream") { if (!fixed.pipes) dispatch({ type: "remove_stream", id: selection.id }); setSelection(null); } else remove(selected);
    },
    arrange: autoLayout, fit, toggleSide: toggleRight, toggleFocus: () => setZen(!zen),
  };
  const publish = () => {
    const call = (name: Exclude<keyof CanvasActions, "selected" | "canPaste" | "sideOpen">) => () => latest.current[name]();
    setCanvas({ actions: {
      selected: latest.current.selected, canPaste: !!clipboard, sideOpen: latest.current.sideOpen,
      settings: call("settings"), results: call("results"), drawing: call("drawing"), copy: call("copy"), paste: call("paste"),
      duplicate: call("duplicate"), remove: call("remove"), arrange: call("arrange"), fit: call("fit"),
      toggleSide: call("toggleSide"), toggleFocus: call("toggleFocus"),
    } });
  };
  useEffect(publish, [selected.join(), right]);
  useEffect(() => () => setCanvas({ actions: null, focus: false }), []);

  const switchDrawing = () => setWorkspace({ drawing: pidMode ? "pfd" : "pid" });
  const find = (label?: string) => (
    <QuickFind label={label} commands={[
      { label: t("studio.fit"), run: fit },
      { label: t("studio.focus"), run: () => setZen(!zen) },
      { label: t(pidMode ? "pid.pfd_long" : "pid.pid_long"), run: switchDrawing },
      ...(phone ? [] : [{ label: t("studio.left"), run: toggleLeft }]),
      { label: t("studio.right"), run: toggleRight },
      { label: t("drawing.panel"), run: openSheet },
      ...(!readOnly && !empty && !fixed.equipment ? [{ label: t("studio.arrange"), run: autoLayout }] : []),
      { label: t("studio.reset"), run: () => {
        const { colors, symbolStyle, margins, hiddenParts, ...layout } = DEFAULT_WORKSPACE;
        setWorkspace(layout); setZen(false); showLeft(false); showRight(!compact);
      } },
      ...STEPS.map(step => ({ label: t(`steps.${step}`), run: () => { location.hash = "/" + step; } })),
      ...doc.units.map(u => ({ label: [u.id, u.label, t(`units.${u.type}`)].filter(Boolean).join(" · "), run: () => {
        inspect(u.id);
        void flow.fitView({ nodes: [{ id: u.id }], maxZoom: 1 });
      } })),
      ...doc.streams.map(s => ({ label: s.id + " · " + s.from.unit + " → " + s.to.unit, run: () => {
        reveal(); setSelection({ kind: "stream", id: s.id });
      } })),
    ]} />
  );

  return (
    <div className="studio flex h-full min-h-0" data-focus={zen}
      style={{ "--opd-sidepanel-w": rightWidth + "px" } as React.CSSProperties}>
      <h1 className="sr-only">{t("pages.flowsheet.title")}</h1>
      {compact && (left || right) && !zen && <button className="drawer-mask" aria-label={t("studio.close")} onClick={dismiss}>
        <X size={21} className={left ? "absolute right-2 top-3" : "absolute left-2 top-3"} />
      </button>}
      {compact && left && !zen && (
        <aside aria-label={t("explorer.title")} className="nav-drawer overflow-y-auto bg-surface"><Explorer issues={issues} /></aside>
      )}
      <div className="relative flex min-w-0 flex-1 flex-col">
      {!phone && <div className="drawing-bar" role="group" aria-label={t("studio.tools")}>
        {compact && <button aria-label={t("studio.left")} title={t("studio.left")} aria-pressed={left && !zen} onClick={toggleLeft}><PanelLeft size={16} /></button>}
        {find()}
        <div role="group" aria-label={t("pid.mode")} style={{ containerType: "normal" }} className="ml-1 flex shrink-0 overflow-hidden rounded-[5px] border border-border">
          {(["pfd", "pid"] as const).map((mode) => (
            <button key={mode} type="button" aria-pressed={drawing === mode} title={t(`pid.${mode}_long`)} onClick={() => setWorkspace({ drawing: mode })}
              className={cn("h-[25px] px-2", drawing === mode ? "bg-accent-soft font-medium text-accent-strong" : "text-muted hover:bg-surface-muted")}>{t(`pid.${mode}`)}</button>
          ))}
        </div>
        <div className="min-w-0 flex-1 overflow-hidden">
          <span className="truncate px-2 text-xs text-muted">{t(pidMode ? "pid.hint" : "equipmentActions.hint")}</span>
        </div>
        {!readOnly && !empty && <button aria-label={t("studio.arrange")} title={t(fixed.equipment ? "drawing.locked" : "studio.arrange")} disabled={fixed.equipment} onClick={autoLayout}><Network size={16} /></button>}
        <button aria-label={t("drawing.panel")} title={t("drawing.panel")} aria-pressed={sheet && right && !zen} onClick={() => (sheet && right && !zen ? setSheet(false) : openSheet())}><Layers size={16} /></button>
        <button className="num" aria-label={t("studio.fit")} title={t("studio.fit")} onClick={fit}>{Math.round(zoom * 100)}%</button>
        <button title={t("studio.focus")} aria-label={t("studio.focus")} aria-pressed={zen} onClick={() => setZen(!zen)}>
          {zen ? <X size={16} /> : <Maximize2 size={16} />}
        </button>
        <button title={t("studio.right")} aria-label={t("studio.right")} aria-pressed={right && !zen} onClick={toggleRight}><PanelRight size={16} /></button>
      </div>}
      <div
        ref={wrapper}
        aria-label={t("flowsheet.canvas_label")}
        data-tour="canvas"
        className="relative min-w-0 flex-1"
        onDragOver={(e) => {
          if (e.dataTransfer.types.includes(DRAG_TYPE)) {
            e.preventDefault();
            e.dataTransfer.dropEffect = "move";
          }
        }}
        onDrop={onDrop}
        onContextMenu={(e) => {
          // Stream numbers are drawn outside React Flow's own lines.
          const tag = (e.target as Element).closest?.("[data-stream]")?.getAttribute("data-stream");
          if (tag) streamMenu(e, tag);
        }}
      >
        <Obstacles.Provider value={obstacles}>
        <ReactFlow<AnyNode, StreamEdgeType>
          nodes={[...nodes, ...marks, ...notes]}
          edges={pidEdges}
          nodeTypes={NODE_TYPES}
          edgeTypes={EDGE_TYPES}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onNodeDragStop={(_, node, moved) => {
            const all = moved.length ? moved : [node];
            all.forEach((n) => n.type === "instrument" ? dropInstrument(n)
              : n.type === "unit" && dispatch({ type: "move_unit", id: n.id, x: Math.round(n.position.x), y: Math.round(n.position.y) }));
            const texts = all.filter((n): n is NoteNodeType => n.type === "note");
            if (texts.length) dropNotes(texts);
          }}
          onConnect={(c) => dispatch({ type: "connect", ...toEndpoints(c) })}
          isValidConnection={isValidConnection}
          onNodesDelete={(deleted) => deleted.forEach((n) => {
            if (n.type === "note") {
              // Both ends of a dimension line are deleted together.
              if (n.data.end !== "to") dispatch({ type: "set_drawing", drawing: removeNote(drawingRecord, n.data.note.id) });
              setNoted(null);
            } else if (n.type !== "instrument") dispatch({ type: "remove_unit", id: n.id });
            else { dispatch({ type: "set_pid", pid: removeItem(pidOf(doc), n.data.instrument.id) }); setPicked(null); }
          })}
          onEdgesDelete={(deleted) => deleted.forEach((e) => dispatch({ type: "remove_stream", id: e.id }))}
          onNodeClick={(e, node) => {
            if (node.type === "note") return pickNote(node.data.note.id);
            setNoted(null);
            if (node.type === "instrument") { setSheet(false); return pick(node.data.instrument.id); }
            const before = selection?.kind === "unit" ? [selection.id] : group;
            select(!(e.ctrlKey || e.metaKey) ? [node.id]
              : before.includes(node.id) ? before.filter((id) => id !== node.id) : [...before, node.id]);
          }}
          onNodeDoubleClick={(_, node) => { if (node.type === "unit") open("unit", node.id); }}
          onEdgeDoubleClick={(_, edge) => open("stream", edge.id)}
          onNodeContextMenu={(e, node) => { if (node.type !== "unit") e.preventDefault(); else unitMenu(e, node.id); }}
          onEdgeContextMenu={(e, edge) => streamMenu(e, edge.id)}
          onPaneContextMenu={(e) => canvasMenu(e as MouseEvent)}
          zoomOnDoubleClick={false}
          onEdgeClick={(_, edge) => { reveal(); setSelection({ kind: "stream", id: edge.id }); }}
          snapToGrid={snap}
          snapGrid={[16, 16]}
          onSelectionEnd={() => {
            const ids = flow.getNodes().filter(n => n.selected && n.type === "unit").map(n => n.id);
            select(ids);
          }}
          onMoveStart={(event) => { if (event) moved.current = true; }}
          onViewportChange={viewport => setZoom(viewport.zoom)}
          onPaneClick={() => { select([]); setPicked(null); setNoted(null); }}
          deleteKeyCode={readOnly ? null : DELETE_KEYS}
          nodesDraggable={!shared}
          nodesConnectable={!readOnly && !fixed.pipes}
          connectionRadius={phone ? 40 : 20}
          minZoom={0.05}
          maxZoom={2}
          proOptions={{ hideAttribution: false }}
        >
          {grid && <Background gap={16} size={1} color="var(--opd-border-strong)" />}
          {!phone && <Controls showInteractive={false} />}
          {unitTaps.length > 0 && <ViewportPortal>
            <svg className="pointer-events-none absolute left-0 top-0 overflow-visible" width={1} height={1}>
              {unitTaps.map(({ id, d }) => <path key={id} data-tap={id} d={d} fill="none" stroke="var(--opd-text)" strokeWidth={1} />)}
            </svg>
          </ViewportPortal>}
          {noteLines.length > 0 && <ViewportPortal>
            <svg className="pointer-events-none absolute left-0 top-0 overflow-visible" width={1} height={1}>
              {noteLines.map(({ note, target }) => <g key={note.id} className={noted === note.id ? "text-accent" : "text-text"}><NoteLine note={note} target={target} /></g>)}
            </svg>
          </ViewportPortal>}
          {map && !empty && <MiniMap pannable zoomable ariaLabel={t("studio.map")} nodeColor="var(--opd-accent)" />}
        </ReactFlow>
        </Obstacles.Provider>
        {!empty && !phone && <TitleBlock solved={!!results} pid={pidMode} />}
        {empty && (
          <div className="absolute inset-x-0 top-0 bottom-0 overflow-auto pt-[6%] pb-12 mx-auto flex max-w-xl flex-col items-center gap-2 px-4 text-center text-sm text-muted">
            {doc.components.length === 0 && (
              <a href="#/components" className="pointer-events-auto font-medium text-accent hover:underline">
                {t("flowsheet.start_components")}
              </a>
            )}
            <p>{t(phone ? "phone.empty" : "flowsheet.empty_canvas")}</p>
            <GoalGallery />
          </div>
        )}
      </div>
      {!zen && !empty && (!phone || dockOpen) && <Dock issues={issues} />}
      {phone && <PhoneTools selection={selection} actions={() => latest.current} readOnly={readOnly} focus={zen}
        results={!!selection && !!results?.[selection.kind === "unit" ? "units" : "streams"][selection.id]}
        table={dockOpen} goal={!!goal} find={find(t("phone.find"))}
        onAdd={() => { setTab("palette"); showRight(true); }}
        onTable={() => setWorkspace({ dockOpen: !dockOpen })}
        onGoal={() => { setTab("properties"); showRight(true); }}
        onMenu={(e) => selection && (selection.kind === "unit" ? unitMenu : streamMenu)(e, selection.id)}
        onClear={() => select([])} />}
      </div>
      {right && !zen && <>
        {!compact && <PanelGrip side="right" />}
        {sheet ? <div className="side-dock flex w-[var(--opd-sidepanel-w)] shrink-0 flex-col bg-surface">
          <DrawingPanel selection={selection} picked={noted} onPick={pickNote} onAdd={(kind) => createNote(kind)} onClose={() => setSheet(false)} />
        </div> : pidMode ? <div className="side-dock flex w-[var(--opd-sidepanel-w)] shrink-0 flex-col bg-surface">
          <PidPanel selection={selection} picked={picked} onPick={pick} />
        </div> : <RightPanel tab={tab} onTab={setTab} readOnly={readOnly} onAdd={(type) => { addUnit(type); if (compact) dismiss(); }}>
          <SidePanel selection={selection} issues={issues} onDeleted={() => { select([]); if (compact) dismiss(); }} />
        </RightPanel>}
      </>}
      {menu && <ContextMenu menu={menu} onClose={closeMenu} />}
      {settings && <SettingsWindow target={settings} issues={issues} onClose={closeSettings} onTab={(tab) => setSettings({ ...settings, tab })} />}
    </div>
  );
}
