import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent, type MouseEvent } from "react";
import { ChartSpline, PanelLeft, PanelRight, Maximize2, Network, Search, X } from "lucide-react";
import { PhoneTools } from "./PhoneTools";
import { PanelGrip } from "./PanelGrip";
import { arrange, besideOthers } from "./arrange";
import {
  Background, Position, ViewportPortal, MiniMap, Controls, MarkerType, ReactFlow, ReactFlowProvider, useReactFlow,
  type Connection, type Edge, type NodeChangeset, type EdgeChangeset,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useTranslation } from "react-i18next";
import { ChevronRight, BookmarkPlus, ClipboardPaste, Copy, FolderOpen, Group, CopyPlus, Gauge, Grid3x3, Layers, ListChecks, Maximize, Plus, Redo2, Settings2, Shapes, StickyNote, SquareDashedMousePointer, Trash2, Undo2, Ungroup } from "lucide-react";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { canConnect, defaultPosition } from "@/state/flowsheet";
import { copyUnits, pasteUnits, type Clip } from "@/state/clipboard";
import { nextId } from "@/state/flowsheet";
import { commandButton, commands, executeCommand, resetLayout, type AddTarget, type CanvasContext, type Command, type ObjectRef, type Objects } from "@/lib/commands";
import { matchesCommandKey } from "@/lib/shortcuts";
import { cn } from "@/lib/utils";
import { DRAG_TYPE } from "./Palette";
import { Dock } from "./Dock";
import type { MenuItem, MenuState, PickFilter } from "./ContextMenu";
import { Explorer } from "./Explorer";
import { RightPanel, type RightTab } from "./RightPanel";
import { setCanvas, useCanvas } from "@/state/canvas";
import { useCompact, usePhone } from "@/lib/useCompact";
import { ContextMenu, DrawingPanel, PidPanel, SettingsWindow, SubPanel } from "@/views";
import { symbolDef, symbolKey } from "./icons";
import { boxesOf, type Box } from "./route";
import { Obstacles, StreamEdge, type StreamEdgeType } from "./StreamEdge";
import { TitleBlock } from "./TitleBlock";
import { goalFor } from "@/goals/goals";
import { GoalGallery } from "@/goals/DesignGoals";
import { SidePanel } from "./SidePanel";
import { useSelection, type SettingsTab } from "@/state/SelectionProvider";
import { useRun } from "@/state/RunProvider";
import { setWorkspace, useWorkspace } from "@/state/workspace";
import { formatNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import type { Stream } from "@/opd/types";
import { unitDef } from "./catalog";
import { UnitNode, type UnitNodeType } from "./UnitNode";
import { InstrumentNode, NODE_PREFIX, type InstrumentNodeType } from "@/pid/InstrumentNode";
import { GRIP, NOTE_PREFIX, NoteNode, type NoteNodeType } from "@/drawing/NoteNode";
import { NoteLine } from "@/drawing/NoteShapes";
import { addNote, drawingOf, editNote, fixedLayer, layerOf, removeNote, targetPoint, type NoteKind } from "@/drawing/model";
import { OUTSIDE, OUTSIDE_PREFIX, OutsideNode, SUB_PREFIX, SubNode, type OutsideNodeType, type SubNodeType } from "@/subflowsheets/SubNode";
import { BLOCK_TYPE, blockOf, blocks as savedBlocks, insertBlock, saveBlock } from "@/subflowsheets/blocks";
import { SUB_WIDTH, dissolveSub, editSub, makeSub, pathTo, portTop, portsOf, sheetFor, sheetView, subHeight, subOf, unitsInside, type SheetEnd } from "@/subflowsheets/model";
import { pipesOf, tapsOfUnits } from "@/pid/pipes";
import { BUBBLE } from "@/pid/symbols";
import { anchor, pidOf, reading, removeItem, type PidTarget } from "@/pid/model";
import { symbolHeight } from "./icons";
import { unitStatus, useIssues } from "./useIssues";
import { useDrawingLabels } from "./drawingLabels";

type AnyNode = UnitNodeType | InstrumentNodeType | NoteNodeType | SubNodeType | OutsideNodeType;
const NODE_TYPES = { unit: UnitNode, instrument: InstrumentNode, note: NoteNode, sub: SubNode, outside: OutsideNode };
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
/** A block is larger than a unit, so its copy goes further. */
const BLOCK_STEP = 150;
const objectsOf = (ids: string[], subs: string[] = []): Objects => [
  ...ids.map((id): ObjectRef => ({ kind: "unit", id })),
  ...subs.map((id): ObjectRef => ({ kind: "sub", id })),
];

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
  const [layersOpen, setLayersOpen] = useState(false);
  const [noted, setNoted] = useState<string | null>(null);
  const compact = useCompact();
  const phone = usePhone();
  const { focus: zen, sheet: wanted } = useCanvas();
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
  const documentState = useFlowsheet();
  const { doc, dispatch, readOnly: shared } = documentState;
  const latestDocument = useRef(documentState);
  latestDocument.current = documentState;
  const readOnly = shared || !!doc.assignment; // structure is fixed in a shared view and in an assignment
  const issues = useIssues(doc);
  // The open subflowsheet (T275); one that is gone leaves the main sheet.
  const sheet = subOf(doc, wanted) ? wanted : null;
  const view = useMemo(() => sheetView(doc, sheet), [doc, sheet]);
  const [blocks, setBlocks] = useState<string[]>([]);
  const flow = useReactFlow();
  const wrapper = useRef<HTMLDivElement>(null);
  useDrawingLabels(wrapper);
  const { selection, setSelection, settings, setSettings } = useSelection();
  const [menu, setMenu] = useState<MenuState | null>(null);
  const closeMenu = useCallback(() => setMenu(null), []);
  const closeSettings = useCallback(() => setSettings(null), [setSettings]);
  // Several units selected together, to copy, move or delete; the side panel shows one unit only.
  const [group, setGroup] = useState<string[]>([]);
  const localPick = useRef<string | null>(null);
  const select = useCallback((ids: string[], subs: string[] = []) => {
    const one = ids.length === 1 && !subs.length;
    localPick.current = one ? ids[0] : null;
    setGroup(one ? [] : ids);
    setBlocks(subs);
    setSelection(one ? { kind: "unit", id: ids[0] } : null);
  }, [setSelection]);
  const { run, snapshot, freshness, inputCheck } = useRun();
  const results = snapshot.objects;

  const unitHasResults = (id: string) => !!Object.keys(results?.units[id] ?? {}).length
    || (doc.units.some((u) => u.id === id && u.type === "product") && doc.streams.some((s) => s.to.unit === id && !!results?.streams[s.id]));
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

  /** Node and handle at both ends of a pipe on this sheet. */
  const ends = (id: string, from: SheetEnd, to: SheetEnd) => {
    const end = (e: SheetEnd) => (e.kind === "unit" ? [e.id, e.port] : e.kind === "sub" ? [SUB_PREFIX + e.id, e.port] : [OUTSIDE_PREFIX + id, "p"]);
    const [[source, sourceHandle], [target, targetHandle]] = [end(from), end(to)];
    return { source, sourceHandle, target, targetHandle };
  };
  /** Where a pipe meets a unit or a block of this sheet. */
  const portPoint = (e: SheetEnd): { x: number; y: number } | null => {
    if (e.kind === "sub") {
      const node = subNodes.find((n) => n.id === SUB_PREFIX + e.id);
      const port = node?.data.ports.find((p) => `${p.unit}:${p.port}` === e.port);
      if (!node || !port) return null;
      const own = node.data.ports.filter((p) => p.side === port.side);
      return { x: node.position.x + (port.side === "in" ? 0 : SUB_WIDTH), y: node.position.y + portTop(node.data.ports, port.side, own.indexOf(port)) };
    }
    const node = nodes.find((n) => n.id === e.id);
    if (!node) return null;
    const key = node.data.symbol ?? node.data.unitType, height = symbolHeight(key), at = symbolDef(key)?.ports[e.port];
    const y = at ? (at[0] === "top" ? 0 : at[0] === "bottom" ? height : at[2]) : height / 2;
    return { x: node.position.x + 48, y: node.position.y + y };
  };

  useEffect(() => {
    setNodes((prev) =>
      view.units.map((u) => {
        const old = prev.find((n) => n.id === u.id);
        return {
          ...(old ?? {}),
          id: u.id,
          type: "unit",
          position: doc.layout?.[u.id] ?? old?.position ?? defaultPosition(doc.units.indexOf(u)),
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
            status: results && !freshness.units.has(u.id) && unitStatus(u.id, doc, issues) === "ok" ? "solved" : unitStatus(u.id, doc, issues),
          },
        } as UnitNodeType;
      }),
    );
    setEdges((prev) =>
      view.streams.map(({ stream: s, from, to }) => {
        const old = prev.find((e) => e.id === s.id);
        const active = selection?.kind === "stream" && selection.id === s.id;
        const stroke = active ? "var(--opd-accent)" : phaseColor(results?.streams[s.id]);
        return {
          ...(old ?? {}),
          id: s.id,
          ...ends(s.id, from, to),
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
  }, [doc, view, issues, results, freshness, selection, group, overlays, units.set, lang]);

  // ---- subflowsheets (T275): blocks, and the units at the other end of the streams that leave this sheet ----
  const [subNodes, setSubNodes] = useState<SubNodeType[]>([]);
  useEffect(() => {
    setSubNodes((prev) => view.subs.map((sub) => {
      const inside = [...unitsInside(doc, sub.id)];
      const states = inside.map((id) => unitStatus(id, doc, issues));
      const worst = (["error", "missing", "unknown"] as const).find((s) => states.includes(s)) ?? (results && inside.every(id => !freshness.units.has(id)) ? "solved" : "ok");
      return {
        ...(prev.find((n) => n.id === SUB_PREFIX + sub.id) ?? {}),
        id: SUB_PREFIX + sub.id, type: "sub", position: sub.at, deletable: false, selected: !hidden.equipment && blocks.includes(sub.id),
        selectable: !hidden.equipment, draggable: fixed.equipment ? false : undefined, style: hidden.equipment ? { visibility: "hidden" } : undefined,
        data: { sub, ports: portsOf(doc, sub.id), count: inside.length, status: worst },
      } as SubNodeType;
    }));
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `fixed` and `hidden` come from the document
  }, [doc, view, issues, results, freshness, blocks]);
  const outside = useMemo((): OutsideNodeType[] => {
    const xs = [...nodes.map((n) => n.position.x), ...subNodes.map((n) => n.position.x)];
    if (!xs.length) return [];
    const used = { in: [] as number[], out: [] as number[] };
    return view.streams.flatMap(({ stream, from, to }) => {
      const side = from.kind === "outside" ? "in" : to.kind === "outside" ? "out" : null;
      if (!side) return [];
      const [far, near] = side === "in" ? [from, to] : [to, from];
      const at = portPoint(near);
      if (!at) return [];
      let y = at.y - OUTSIDE.height / 2;
      while (used[side].some((v) => Math.abs(v - y) < OUTSIDE.height + 12)) y += OUTSIDE.height + 12;
      used[side].push(y);
      const x = side === "in" ? Math.min(...xs) - OUTSIDE.width - 80 : Math.max(...xs) + SUB_WIDTH + 80;
      return [{ id: OUTSIDE_PREFIX + stream.id, type: "outside", position: { x, y }, draggable: false, selectable: false, deletable: false, connectable: false,
        // Its size and port are known, so it is not measured again each time it is placed anew.
        width: OUTSIDE.width, height: OUTSIDE.height, measured: { ...OUTSIDE },
        handles: [{ id: "p", type: side === "in" ? "source" as const : "target" as const, position: side === "in" ? Position.Right : Position.Left, x: side === "in" ? OUTSIDE.width : 0, y: OUTSIDE.height / 2, width: 0, height: 0 }],
        data: { unit: far.id, side } }];
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `portPoint` reads the nodes
  }, [view, nodes, subNodes]);

  // Pipes go around the equipment (T274); a new list only when something moved or changed its drawing.
  const spaces = JSON.stringify([
    ...nodes.flatMap((n) => boxesOf({ id: n.id, type: n.data.unitType, label: n.data.label }, n.data.symbol, n.position)),
    ...[...subNodes.map((n) => ({ ...n.position, w: SUB_WIDTH, h: subHeight(n.data.ports) + 20 })), ...outside.map((n) => ({ ...n.position, w: OUTSIDE.width, h: OUTSIDE.height }))]
      .map(({ x, y, w, h }) => ({ left: x, top: y, right: x + w, bottom: y + h })),
  ]);
  const obstacles = useMemo(() => JSON.parse(spaces) as Box[], [spaces]);

  // ---- P&ID mode (T271): instruments are nodes of their own; pipes draw their valves and measuring points ----
  const place = (id: string) => doc.layout?.[id] ?? defaultPosition(doc.units.findIndex((u) => u.id === id));
  /** The place of what stands for a unit on this sheet: itself, its block, or the end of the stream that leads to it. */
  const placeFor = (target: PidTarget) => (id: string) => {
    if (target.kind === "unit") return place(id);
    const line = view.streams.find((s) => s.stream.id === target.id);
    const end = line && (line.stream.from.unit === id ? line.from : line.to);
    return (end?.kind === "sub" ? subOf(doc, end.id)?.at : end?.kind === "outside" ? outside.find((n) => n.id === OUTSIDE_PREFIX + target.id)?.position : undefined) ?? place(id);
  };
  const seen = (target: PidTarget) => (target.kind === "unit" ? view.units.some((u) => u.id === target.id) : view.streams.some((s) => s.stream.id === target.id));
  useEffect(() => {
    setMarks((prev) => (pidMode && !hidden.instruments ? pidOf(doc).instruments : []).filter((i) => seen(i.measures)).map((instrument) => {
      const from = anchor(instrument.measures, doc, placeFor(instrument.measures));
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
  }, [doc, view, pidMode, picked, results, units.set, lang]);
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
    if (!id) return;
    const own = drawingRecord.notes.find((n) => n.id === id);
    if (own && (own.sheet ?? null) !== sheet) setCanvas({ sheet: own.sheet ?? null });
    setLayersOpen(true); showRight(true);
  }, [drawingRecord, sheet]);
  useEffect(() => {
    setNotes((prev) => (hidden.notes ? [] : drawingRecord.notes.filter((n) => (n.sheet ?? null) === sheet)).flatMap((note) => (note.kind === "dimension" ? ["at", "to"] as const : [undefined]).map((end): NoteNodeType => {
      const id = NOTE_PREFIX + note.id + (end ? `:${end}` : "");
      const at = end === "to" ? note.to ?? note.at : note.at;
      return {
        ...(prev.find((n) => n.id === id) ?? {}), id, type: "note", data: { note, end }, selected: noted === note.id,
        position: end ? { x: at.x - GRIP / 2, y: at.y - GRIP / 2 } : at,
        deletable: !fixed.notes, draggable: fixed.notes ? false : undefined, connectable: false,
      };
    })));
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `fixed` and `hidden` come from the document
  }, [doc, sheet, noted]);
  const noteEnd = (n: NoteNodeType) => (n.data.end ? { x: n.position.x + GRIP / 2, y: n.position.y + GRIP / 2 } : n.position);
  // Only a callout at a stream needs the pipes; they follow the units while these are dragged.
  const routes = notes.some((n) => n.data.note.target?.kind === "stream")
    ? pipesOf({ ...doc, units: view.units, streams: view.streams.filter((s) => s.from.kind === "unit" && s.to.kind === "unit").map((s) => s.stream) }, (id) => nodes.find((n) => n.id === id)?.position ?? place(id)) : [];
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
    const from = target && anchor(target, doc, placeFor(target));
    // Notes added one after another do not cover each other.
    let spot = from ? { x: from.x + 110, y: from.y - 60 } : { x: middle.x, y: middle.y };
    while (drawingRecord.notes.some((n) => Math.abs(n.at.x - spot.x) < 20 && Math.abs(n.at.y - spot.y) < 20)) spot = { x: spot.x + 24, y: spot.y - 30 };
    const start = { x: Math.round(spot.x), y: Math.round(spot.y) };
    const next = addNote(drawingRecord, { kind, at: start, text, ...(sheet ? { sheet } : {}), ...(target ? { target: { kind: target.kind, id: target.id } } : {}),
      ...(kind === "dimension" ? { to: { x: start.x + 120, y: start.y } } : {}) });
    dispatch({ type: "set_drawing", drawing: next.drawing });
    pickNote(next.id);
  };
  const dropInstrument = (node: InstrumentNodeType) => {
    const pid = pidOf(doc);
    const i = node.data.instrument;
    const from = anchor(i.measures, doc, placeFor(i.measures));
    const at = { x: Math.round(node.position.x + BUBBLE / 2 - from.x), y: Math.round(node.position.y + BUBBLE / 2 - from.y) };
    dispatch({ type: "set_pid", pid: { ...pid, instruments: pid.instruments.map((e) => (e.id === i.id ? { ...e, at } : e)) } });
  };

  const onNodesChange = useCallback((changes: NodeChangeset<AnyNode>) => {
    setNodes((n) => changes.applyTo(n) as UnitNodeType[]);
    setMarks((n) => changes.applyTo(n) as InstrumentNodeType[]);
    setNotes((n) => changes.applyTo(n) as NoteNodeType[]);
    setSubNodes((n) => changes.applyTo(n) as SubNodeType[]);
  }, []);
  const onEdgesChange = useCallback((changes: EdgeChangeset<StreamEdgeType>) => setEdges((e) => changes.applyTo(e)), []);

  /** A port of a block is the port of a unit inside: `unit:port`. */
  const endpoint = (node: string, handle?: string | null) => {
    const [unit, port] = node.startsWith(SUB_PREFIX) ? (handle ?? ":").split(":") : [node, handle ?? ""];
    return { unit, port };
  };
  const toEndpoints = (c: Connection | Edge) => ({
    from: endpoint(c.source, c.sourceHandle),
    to: endpoint(c.target, c.targetHandle),
  });

  const isValidConnection = useCallback(
    (c: Connection | Edge) => {
      const { from, to } = toEndpoints(c);
      return canConnect(doc, from, to);
    },
    [doc],
  );

  /** The process and sheet that the view was last fitted to. */
  const shownAs = `${doc.name}/${sheet ?? ""}`;
  const fitted = useRef<string | null>(null);
  const addUnit = useCallback(
    (unitType: string, position?: { x: number; y: number }, link: { after?: { unit: string; port: string }; into?: string } = {}) => {
      let pos = position;
      if (!pos) {
        const rect = wrapper.current?.getBoundingClientRect();
        const center = rect ? flow.screenToFlowPosition({ x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 }) : { x: 200, y: 150 };
        pos = besideOthers({ x: center.x - 48, y: center.y - 32 }, view.units.map((u) => place(u.id)));
      }
      // The first unit of an empty sheet stays where it was put; the view does not move to it.
      if (!view.units.length && !view.subs.length) fitted.current = shownAs;
      // The palette names a subtype as `type.subtype`.
      const [type, symbol] = unitType.split(".");
      const at = (v: number) => (snap ? Math.round(v / 16) * 16 : Math.round(v));
      dispatch({ type: "add_unit", unitType: type, symbol, x: at(pos.x), y: at(pos.y), sheet, ...link });
      return nextId(unitDef(type)?.prefix ?? "U", doc.units.map((u) => u.id));
    },
    [dispatch, doc.units, view, flow, snap, sheet, shownAs],
  );

  /** From the palette: a unit, or a saved block (T276). */
  const addTile = (type: string, position?: { x: number; y: number }) => {
    if (!type.startsWith(BLOCK_TYPE)) return void addUnit(type, position);
    const block = savedBlocks().find((b) => BLOCK_TYPE + b.id === type)?.doc;
    const rect = wrapper.current?.getBoundingClientRect();
    const middle = position ?? (rect ? flow.screenToFlowPosition({ x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 }) : { x: 200, y: 150 });
    const at = { x: Math.round(middle.x), y: Math.round(middle.y) };
    while (view.subs.some((s) => Math.abs(s.at.x - at.x) < 150 && Math.abs(s.at.y - at.y) < 110)) at.y += 120;
    const added = block && insertBlock(doc, block, at, sheet);
    if (!added) return;
    dispatch({ type: "insert_block", block, at, sheet });
    select([], [added.id]);
  };
  const [kept, setKept] = useState<{ id: string; ok: boolean } | null>(null);
  const keep = (id: string) => { const block = blockOf(doc, id); if (block) setKept({ id, ok: saveBlock(block) }); };
  const onDrop = (e: DragEvent) => {
    const unitType = e.dataTransfer.getData(DRAG_TYPE);
    if (!unitType) return;
    e.preventDefault();
    const p = flow.screenToFlowPosition({ x: e.clientX, y: e.clientY });
    addTile(unitType, { x: p.x - 48, y: p.y - 32 });
  };

  const copy = useCallback((ids: string[], subs: string[] = []) => {
    const clip = copyUnits(doc, ids, subs);
    if (clip) {
      clipboard = clip;
      pastes = 0;
    }
    return !!clip;
  }, [doc]);
  const paste = useCallback((clip: Clip | null, offset: number) => {
    if (!clip) return;
    const { ids, subs } = pasteUnits(doc, clip, offset, sheet);
    dispatch({ type: "paste", clip, offset, sheet });
    select(ids, subs);
  }, [doc, dispatch, select, sheet]);
  const duplicate = useCallback((ids: string[], subs: string[] = []) => paste(copyUnits(doc, ids, subs), subs.length ? BLOCK_STEP : PASTE_STEP), [doc, paste]);
  const pasteClipboard = useCallback(() => paste(clipboard, (clipboard?.subflowsheets ? BLOCK_STEP : PASTE_STEP) * ++pastes), [paste]);

  // ---- right-click menus (T169) ----
  /** The nearest spot at or below `at` that no other unit covers. */
  const freeSpot = (at: { x: number; y: number }) => {
    const spot = { ...at };
    while (view.units.some((u) => Math.abs(place(u.id).x - spot.x) < 90 && Math.abs(place(u.id).y - spot.y) < 90)) spot.y += 100;
    return spot;
  };
  const openLayers = () => { setLayersOpen(true); setZen(false); showRight(true); showLeft(false); };
  const show = (e: MouseEvent, title: string, items: MenuItem[]) => {
    e.preventDefault();
    // Opened from the keyboard, the event has no position of its own.
    const box = e.clientX || e.clientY ? null : (e.target as Element).getBoundingClientRect();
    setMenu({ x: box ? box.left : e.clientX, y: box ? box.bottom : e.clientY, title, items });
  };
  const remove = (objects: Objects) => {
    const units = new Set(objects.flatMap(({ kind, id }) => kind === "unit" ? [id] : kind === "sub" ? [...unitsInside(doc, id)] : []));
    const noteIds = objects.filter(({ kind }) => kind === "note");
    if (noteIds.length) {
      dispatch({ type: "set_drawing", drawing: noteIds.reduce((drawing, { id }) => removeNote(drawing, id), drawingRecord) });
      setNoted(null);
    }
    const instruments = objects.filter(({ kind }) => kind === "instrument");
    if (instruments.length) {
      dispatch({ type: "set_pid", pid: instruments.reduce((pid, { id }) => removeItem(pid, id), pidOf(doc)) });
      setPicked(null);
    }
    for (const { kind, id } of objects) {
      if (kind === "stream" && doc.streams.some((s) => s.id === id && !units.has(s.from.unit) && !units.has(s.to.unit)))
        dispatch({ type: "remove_stream", id });
    }
    units.forEach((id) => dispatch({ type: "remove_unit", id }));
    if (objects.some(({ kind }) => kind === "unit" || kind === "stream" || kind === "sub")) select([]);
  };

  const menuItem = <T,>(command: Command<CanvasContext, T>, target: T, icon: Exclude<MenuItem, "separator">["icon"],
    extra?: Partial<Exclude<MenuItem, "separator">>): MenuItem => {
    const { onClick, ...props } = bind(command, target);
    return { ...props, icon, keys: command.keys[0], onSelect: onClick, ...extra };
  };
  const historyItem = (command: typeof commands.undo, icon: typeof Undo2, label: string): MenuItem => {
    const { onClick, ...props } = commandButton(command, documentState, undefined, () => latestDocument.current);
    return { ...props, label, icon, keys: command.keys[0], onSelect: onClick };
  };

  // ---- subflowsheets ----
  const enter = (id: string | null) => { select([]); setCanvas({ sheet: id }); };
  const makeBlock = (ids: string[], subs: string[]) => {
    const made = makeSub(doc, sheet, ids, subs, t("sub.new_name"), place);
    if (!made) return;
    dispatch({ type: "set_subflowsheets", subflowsheets: made.doc.subflowsheets });
    select([], [made.id]);
  };
  const dissolve = (id: string) => {
    const next = dissolveSub(doc, id);
    dispatch({ type: "set_subflowsheets", subflowsheets: next.subflowsheets, drawing: next.drawing });
    select([]);
  };
  const subMenu = (e: MouseEvent, id: string) => {
    const sub = subOf(doc, id);
    if (!sub) return;
    const many = blocks.includes(id) && blocks.length + group.length > 1;
    const [ids, subs] = many ? [group, blocks] : [[], [id]];
    if (!many) select([], [id]);
    show(e, many ? t("sub.chosen", { n: ids.length + subs.length }) : `${id} · ${sub.name}`, [
      ...(many ? [] : [
        menuItem(commands.openBlock, objectsOf([], [id]), FolderOpen, { keys: t("menu.double_click") }),
        menuItem(commands.keepBlock, objectsOf([], [id]), BookmarkPlus),
        menuItem(commands.dissolveBlock, objectsOf([], [id]), Ungroup),
      ]),
      menuItem(commands.makeBlock, objectsOf(ids, subs), Group),
      ...(ids.length + subs.length > 1 ? [
        menuItem(commands.align, { objects: objectsOf(ids, subs) }, Shapes),
        menuItem(commands.distribute, { objects: objectsOf(ids, subs) }, Shapes),
      ] : []),
      menuItem(commands.cut, objectsOf(ids, subs), Copy),
      "separator",
      menuItem(commands.copy, objectsOf(ids, subs), Copy),
      menuItem(commands.duplicate, objectsOf(ids, subs), CopyPlus),
      "separator",
      menuItem(commands.remove, objectsOf(ids, subs), Trash2, { label: t("sub.delete"), keys: undefined, danger: true }),
    ]);
  };

  const insert = (type: string, stream: Stream) => {
    const [a, b] = [place(stream.from.unit), place(stream.to.unit)];
    select([addUnit(type, freeSpot({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }), { into: stream.id })]);
  };

  /** The pane with the instruments; a phone has it closed until it is asked for. */
  const instruments: MenuItem[] = pidMode ? [{ label: t("pid.panel"), icon: Gauge, onSelect: () => { setZen(false); showRight(true); } }] : [];
  const addMenuItem = (command: typeof commands.add, to: AddTarget, filter: PickFilter, label?: string): MenuItem =>
    menuItem(command, { to }, Plus, {
      label: label ?? t(command.name), filter,
      onPick: (type) => executeCommand(command, latest.current, { to, type }),
    });

  const unitMenu = (e: MouseEvent, id: string) => {
    const unit = doc.units.find((u) => u.id === id);
    if (!unit) return;
    const chosen = nodes.filter((n) => n.selected).map((n) => n.id);
    const ids = chosen.includes(id) ? chosen : [id];
    if (ids.length === 1 && !(chosen.includes(id) && blocks.length)) select(ids);
    // Blocks chosen with the unit go with it.
    const subs = ids.length + blocks.length > 1 && chosen.includes(id) ? blocks : [];
    const edit: MenuItem[] = [
      menuItem(commands.makeBlock, objectsOf(ids, subs), Group),
      menuItem(commands.copy, objectsOf(ids, subs), Copy),
      menuItem(commands.duplicate, objectsOf(ids, subs), CopyPlus),
      "separator",
      menuItem(commands.remove, objectsOf(ids), Trash2, { danger: true }),
    ];
    if (ids.length + subs.length > 1) return show(e, t(subs.length ? "sub.chosen" : "menu.units", { n: ids.length + subs.length }), edit);
    const outlets = unitDef(unit.type)?.outlets ?? [];
    const after = outlets.map((port) => {
      // An outlet in use keeps its target: the new unit goes in between.
      const used = doc.streams.find((s) => s.from.unit === id && s.from.port === port);
      return addMenuItem(commands.addAfter, used ? { stream: used.id } : { unit: id, port }, used ? "through" : "inlet",
        outlets.length > 1 ? t("menu.add_to_port", { port: t(`flowsheet.ports.${port}`) }) : undefined);
    });
    const profile = results?.profiles?.[id];
    const chart = profile && commandButton(commands.chart, undefined, { source: { kind: "profile", unitId: id }, expected: profile });
    show(e, [id, unit.label || t(`units.${unit.type}`)].join(" · "), [
      menuItem(commands.settings, objectsOf([id]), Settings2, { keys: t("menu.double_click") }),
      menuItem(commands.results, objectsOf([id]), ListChecks),
      ...(chart ? [{ label: chart.label, icon: ChartSpline, onSelect: chart.onClick }] : []),
      menuItem(commands.drawing, objectsOf([id]), Shapes),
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
      menuItem(commands.settings, [{ kind: "stream", id }], Settings2, { keys: t("menu.double_click") }),
      menuItem(commands.results, [{ kind: "stream", id }], ListChecks),
      menuItem(commands.source, [{ kind: "stream", id }], Network),
      menuItem(commands.target, [{ kind: "stream", id }], Network),
      menuItem(commands.reconnect, { id }, Network),
      ...instruments,
      "separator",
      addMenuItem(commands.insert, { stream: id }, "through"),
      "separator",
      menuItem(commands.remove, [{ kind: "stream", id }], Trash2, { label: t("menu.delete_stream"), danger: true }),
    ]);
  };

  const canvasMenu = (e: MouseEvent) => {
    const at = flow.screenToFlowPosition({ x: e.clientX, y: e.clientY });
    show(e, t("pages.flowsheet.title"), [
      addMenuItem(commands.add, { at }, "any"),
      menuItem(commands.note, at, StickyNote),
      menuItem(commands.paste, undefined, ClipboardPaste),
      menuItem(commands.selectAll, undefined, SquareDashedMousePointer),
      "separator",
      historyItem(commands.undo, Undo2, t("menu.undo")),
      historyItem(commands.redo, Redo2, t("menu.redo")),
      "separator",
      menuItem(commands.fit, true, Maximize, { label: t("menu.fit") }),
      { label: t(pidMode ? "pid.pfd_long" : "pid.pid_long"), icon: Gauge, onSelect: commandButton(pidMode ? commands.pfd : commands.pid, undefined, undefined).onClick },
      menuItem(commands.layers, undefined, Layers),
      menuItem(commands.reset, undefined, Settings2),
      { label: grid ? t("menu.grid_off") : t("menu.grid_on"), icon: Grid3x3, onSelect: commandButton(commands.grid, undefined, undefined).onClick },
    ]);
  };

  // An opened design goal shows its description, which is in the properties.
  const goal = goalFor(doc)?.id;
  useEffect(() => { if (goal) setTab("properties"); }, [goal]);
  useEffect(() => {
    setTab(selection ? "properties" : "palette");
    if (selection && (selection.kind !== "unit" || selection.id !== localPick.current)) reveal();
    localPick.current = null;
    // What is picked elsewhere, for example in a table, is shown on its own sheet.
    if (selection && !seen(selection)) setCanvas({ sheet: sheetFor(doc, selection) });
    if (selection) setBlocks([]);
  }, [selection]);
  const inspect = (id: string) => {
    reveal();
    select([id]);
  };

  const moved = useRef(false);
  const margin = phone ? 0.24 : 0.12;
  const fit = () => { moved.current = false; void flow.fitView({ padding: phone ? margin : 0.16, maxZoom: 1.3 }); };
  // Another process, or a return to this view, is shown whole once its units have been measured.
  const measured = nodes.length === view.units.length && nodes.every((n, i) => n.id === view.units[i].id && n.measured?.width)
    && subNodes.length === view.subs.length && subNodes.every((n, i) => n.data.sub.id === view.subs[i].id && n.measured?.width);
  useEffect(() => {
    if (!measured || fitted.current === shownAs || !(nodes.length + subNodes.length)) return;
    fitted.current = shownAs;
    void flow.fitView({ maxZoom: 1, padding: margin });
  }, [measured, nodes.length, subNodes.length, shownAs, flow]);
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
    // Blocks are arranged like units; streams that leave this sheet do not count.
    const name = (e: SheetEnd) => ({ unit: e.kind === "sub" ? SUB_PREFIX + e.id : e.id, port: e.port });
    const points = arrange({ ...doc, units: [...view.units, ...view.subs.map((s) => ({ id: SUB_PREFIX + s.id, type: "" }))],
      streams: view.streams.filter((s) => s.from.kind !== "outside" && s.to.kind !== "outside").map((s) => ({ ...s.stream, from: name(s.from), to: name(s.to) })) });
    let moved = doc;
    for (const { id, x, y } of points) {
      if (id.startsWith(SUB_PREFIX)) moved = editSub(moved, id.slice(SUB_PREFIX.length), { at: { x, y } }); else dispatch({ type: "move_unit", id, x, y });
    }
    if (moved !== doc) dispatch({ type: "set_subflowsheets", subflowsheets: moved.subflowsheets });
    // The streams that leave this sheet have ends of their own, which are placed after this.
    if (sheet) { setTimeout(() => void flow.fitView({ maxZoom: 1, padding: margin }), 60); return; }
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

  // Menus retain the object IDs they opened for; execution reads the current canvas.
  const selected: Objects = picked && pidMode ? [{ kind: "instrument", id: picked }]
    : objectsOf(selection?.kind === "unit" ? [selection.id] : group, blocks);
  const target: Objects = selection?.kind === "stream" ? [selection] : selected;
  const splitObjects = (objects: Objects): [string[], string[]] => [
    objects.filter(({ kind }) => kind === "unit").map(({ id }) => id),
    objects.filter(({ kind }) => kind === "sub").map(({ id }) => id),
  ];
  const context: CanvasContext = {
    doc, readOnly, canPaste: !!clipboard,
    hasResults: ({ kind, id }) => kind === "unit" ? unitHasResults(id)
      || (doc.units.some((u) => u.id === id && u.type === "feed") && doc.streams.some((s) => s.from.unit === id && !!results?.streams[s.id]))
      : !!results?.streams[id],
    inspectInstrument: (id) => { pick(id); setLayersOpen(false); showRight(true); showLeft(false); },
    open: ({ kind, id }, tab) => { if (kind === "unit" || kind === "stream") open(kind, id, tab); },
    copy: (objects) => { if (copy(...splitObjects(objects))) { latest.current.canPaste = true; publish(); } },
    duplicate: (objects) => duplicate(...splitObjects(objects)),
    addUnit: (to, type) => {
      if ("at" in to) return select([addUnit(type, { x: to.at.x - 48, y: to.at.y - 32 })]);
      if ("stream" in to) return insert(type, doc.streams.find((s) => s.id === to.stream)!);
      const unit = doc.units.find((u) => u.id === to.unit)!;
      const ports = symbolDef(symbolKey(unit, undefined, doc.layout?.[unit.id]?.symbol))?.ports;
      const side = ports?.[to.port]?.[0];
      const from = place(to.unit);
      const at = freeSpot({ x: from.x + 160, y: from.y + (side === "top" ? -120 : side === "bottom" ? 120 : 0) });
      select([addUnit(type, at, { after: { unit: to.unit, port: to.port } })]);
    },
    addNote: (at) => createNote("note", at),
    selectAll: () => select(view.units.map((u) => u.id), view.subs.map((s) => s.id)),
    makeBlock: (objects) => makeBlock(...splitObjects(objects)),
    enter, keep, dissolve,
    remove, paste: pasteClipboard, arrange: autoLayout,
    align: (objects, direction) => {
      void import("./applyAlignment").then(({ applyAlignment }) => {
        if (latest.current.doc === doc) applyAlignment(doc, id => flow.getNode(id), dispatch, objects, direction);
      });
    },
    reconnect: (id, end, port) => dispatch({ type: "reconnect", id, end, port }),
    locate: (object) => {
      if (object.kind === "unit") {
        inspect(object.id);
        setTimeout(() => void flow.fitView({ nodes: [{ id: object.id }], maxZoom: 1 }), 0);
      } else if (object.kind === "stream") {
        reveal();
        setSelection({ kind: "stream", id: object.id });
      }
    },
    fit: (fromMenu) => { if (fromMenu) void flow.fitView({ maxZoom: 1, padding: 0.12 }); else fit(); },
    toggleSide: toggleRight, toggleFocus: () => setZen(!zen), toggleLeft, layers: openLayers,
    reset: () => {
      resetLayout(); setZen(false); showLeft(false); showRight(!compact);
    },
  };
  const latest = useRef(context);
  latest.current = context;
  const bind = <T,>(command: Command<CanvasContext, T>, to: T) => commandButton(command, latest.current, to, () => latest.current);
  const publish = () => setCanvas({ actions: { selected, sideOpen: right, bind,
    locate: object => latest.current.locate?.(object),
    center: () => flow.screenToFlowPosition({ x: innerWidth / 2, y: innerHeight / 2 }),
  } });
  useEffect(publish, [doc, readOnly, selection, group, blocks, right, results, picked, pidMode]);
  useEffect(() => () => setCanvas({ actions: null, focus: false }), []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (matchesCommandKey(commands.paste, event)) {
        if (!clipboard) return;
        event.preventDefault();
        executeCommand(commands.paste, latest.current, undefined);
        return;
      }
      const command = [commands.copy, commands.cut, commands.duplicate, commands.remove].find((candidate) => matchesCommandKey(candidate, event));
      if (!command || (command === commands.copy && window.getSelection()?.toString())) return;
      if (command === commands.remove && event.target instanceof Element && event.target.closest(".nokey, [role=menu]")) return;
      const objects = command === commands.remove ? [
        ...objectsOf(nodes.filter((n) => n.selected).map((n) => n.id)),
        ...edges.filter((edge) => edge.selected).map(({ id }): ObjectRef => ({ kind: "stream", id })),
        ...marks.filter((n) => n.selected).map((n): ObjectRef => ({ kind: "instrument", id: n.data.instrument.id })),
        ...notes.filter((n) => n.selected && n.data.end !== "to").map((n): ObjectRef => ({ kind: "note", id: n.data.note.id })),
      ] : objectsOf(nodes.filter((n) => n.selected).map((n) => n.id), blocks);
      if (!objects.length) return;
      event.preventDefault();
      executeCommand(command, latest.current, objects);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [nodes, edges, marks, notes, blocks]);

  const invoke = <T,>(command: Command<CanvasContext, T>, to: T) => bind(command, to).onClick;
  const find = (label?: string) => (
    <button type="button" title={t("studio.find") + " (Ctrl+K)"} aria-label={label ?? `${t("studio.find")} Ctrl K`}
      onClick={commandButton(commands.search, undefined, undefined).onClick}>
      {label ? <><Search size={20} /><span>{label}</span></> : <><Search size={16} /><kbd>Ctrl K</kbd></>}
    </button>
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
        {compact && <button aria-label={t("studio.left")} title={t("studio.left")} aria-pressed={left && !zen} onClick={invoke(commands.left, undefined)}><PanelLeft size={16} /></button>}
        {find()}
        <div role="group" aria-label={t("pid.mode")} style={{ containerType: "normal" }} className="ml-1 flex shrink-0 overflow-hidden rounded-[5px] border border-border">
          {(["pfd", "pid"] as const).map((mode) => (
            <button key={mode} type="button" aria-pressed={drawing === mode} title={t(`pid.${mode}_long`)} onClick={commandButton(commands[mode], undefined, undefined).onClick}
              className={cn("h-[25px] px-2", drawing === mode ? "bg-accent-soft font-medium text-accent-strong" : "text-muted hover:bg-surface-muted")}>{t(`pid.${mode}`)}</button>
          ))}
        </div>
        <div className="min-w-0 flex-1 overflow-hidden">
          <span className="truncate px-2 text-xs text-muted">{t(pidMode ? "pid.hint" : "equipmentActions.hint")}</span>
        </div>
        {!readOnly && !empty && <button aria-label={t("studio.arrange")} title={t(fixed.equipment ? "drawing.locked" : "studio.arrange")} disabled={fixed.equipment} onClick={invoke(commands.arrange, undefined)}><Network size={16} /></button>}
        <button aria-label={t("drawing.panel")} title={t("drawing.panel")} aria-pressed={layersOpen && right && !zen} onClick={() => (layersOpen && right && !zen ? setLayersOpen(false) : openLayers())}><Layers size={16} /></button>
        <button className="num" aria-label={`${t("studio.fit")} ${Math.round(zoom * 100)}%`} title={t("studio.fit")} onClick={invoke(commands.fit, undefined)}>{Math.round(zoom * 100)}%</button>
        <button title={t("studio.focus")} aria-label={t("studio.focus")} aria-pressed={zen} onClick={invoke(commands.focus, undefined)}>
          {zen ? <X size={16} /> : <Maximize2 size={16} />}
        </button>
        <button title={t("studio.right")} aria-label={t("studio.right")} aria-pressed={right && !zen} onClick={invoke(commands.side, undefined)}><PanelRight size={16} /></button>
      </div>}
      {sheet && (
        <nav aria-label={t("sub.path")} className="flex shrink-0 flex-wrap items-center gap-1 border-b border-border bg-surface-muted px-3 py-1 text-xs">
          <button type="button" onClick={() => enter(null)} className="rounded-sm px-1 text-accent-strong hover:underline">{t("sub.main")}</button>
          {pathTo(doc, sheet).map((s) => <span key={s.id} className="flex items-center gap-1">
            <ChevronRight aria-hidden className="size-3 text-muted" />
            {s.id === sheet ? <span aria-current="page" className="px-1 font-medium">{s.name}</span>
              : <button type="button" onClick={() => enter(s.id)} className="rounded-sm px-1 text-accent-strong hover:underline">{s.name}</button>}
          </span>)}
        </nav>
      )}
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
          nodes={[...nodes, ...subNodes, ...outside, ...marks, ...notes]}
          edges={pidEdges}
          nodeTypes={NODE_TYPES}
          edgeTypes={EDGE_TYPES}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onNodeDragStop={(_, node, moved) => {
            const all = moved.length ? moved : [node];
            all.forEach((n) => n.type === "instrument" ? dropInstrument(n)
              : n.type === "unit" && dispatch({ type: "move_unit", id: n.id, x: Math.round(n.position.x), y: Math.round(n.position.y) }));
            const subs = all.filter((n): n is SubNodeType => n.type === "sub");
            if (subs.length) dispatch({ type: "set_subflowsheets", subflowsheets: subs.reduce((d, n) => editSub(d, n.data.sub.id, { at: { x: Math.round(n.position.x), y: Math.round(n.position.y) } }), doc).subflowsheets });
            const texts = all.filter((n): n is NoteNodeType => n.type === "note");
            if (texts.length) dropNotes(texts);
          }}
          onConnect={(c) => dispatch({ type: "connect", ...toEndpoints(c) })}
          isValidConnection={isValidConnection}
          onKeyDown={(e) => {
            // Enter does what a click does, and on something already chosen what a double click does (T1022).
            const item = e.target as Element;
            if (e.key !== "Enter" || !item.matches(".react-flow__node, .react-flow__edge")) return;
            const id = item.getAttribute("data-id");
            item.dispatchEvent(new MouseEvent(selection && id?.endsWith(selection.id) && item.classList.contains("selected") ? "dblclick" : "click", { bubbles: true }));
          }}
          onNodeClick={(e, node) => {
            if (node.type === "note") return pickNote(node.data.note.id);
            setNoted(null);
            if (node.type === "outside") return;
            if (node.type === "instrument") { setLayersOpen(false); return pick(node.data.instrument.id); }
            if (node.type === "sub") {
              const id = node.data.sub.id, more = e.ctrlKey || e.metaKey;
              const others = selection?.kind === "unit" ? [selection.id] : group;
              reveal();
              setLayersOpen(false);
              return more ? select(others, blocks.includes(id) ? blocks.filter((b) => b !== id) : [...blocks, id]) : select([], [id]);
            }
            const before = selection?.kind === "unit" ? [selection.id] : group;
            select(!(e.ctrlKey || e.metaKey) ? [node.id]
              : before.includes(node.id) ? before.filter((id) => id !== node.id) : [...before, node.id], e.ctrlKey || e.metaKey ? blocks : []);
          }}
          onNodeDoubleClick={(_, node) => { if (node.type === "unit") invoke(commands.settings, objectsOf([node.id]))(); else if (node.type === "sub") invoke(commands.openBlock, objectsOf([], [node.data.sub.id]))(); else if (node.type === "outside") setSelection({ kind: "unit", id: node.data.unit }); }}
          onEdgeDoubleClick={(_, edge) => invoke(commands.settings, [{ kind: "stream", id: edge.id }])()}
          onNodeContextMenu={(e, node) => { if (node.type === "unit") unitMenu(e, node.id); else if (node.type === "sub") subMenu(e, node.data.sub.id); else e.preventDefault(); }}
          onEdgeContextMenu={(e, edge) => streamMenu(e, edge.id)}
          onPaneContextMenu={(e) => canvasMenu(e as MouseEvent)}
          zoomOnDoubleClick={false}
          onEdgeClick={(_, edge) => { reveal(); setSelection({ kind: "stream", id: edge.id }); }}
          snapToGrid={snap}
          snapGrid={[16, 16]}
          onSelectionEnd={() => {
            const chosen = flow.getNodes().filter(n => n.selected);
            select(chosen.filter(n => n.type === "unit").map(n => n.id), chosen.filter(n => n.type === "sub").map(n => n.id.slice(SUB_PREFIX.length)));
          }}
          onMoveStart={(event) => { if (event) moved.current = true; }}
          onViewportChange={viewport => setZoom(viewport.zoom)}
          onPaneClick={() => { select([]); setPicked(null); setNoted(null); }}
          deleteKeyCode={null}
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
              {noteLines.map(({ note, target }) => <g key={note.id} className={noted === note.id ? "text-accent-strong" : "text-text"}><NoteLine note={note} target={target} /></g>)}
            </svg>
          </ViewportPortal>}
          {map && !empty && <MiniMap pannable zoomable ariaLabel={t("studio.map")} nodeColor="var(--opd-accent)" />}
        </ReactFlow>
        </Obstacles.Provider>
        {!empty && !phone && <TitleBlock solved={!!snapshot.full} pid={pidMode} />}
        {empty && (
          <div className="absolute inset-x-0 top-0 bottom-0 overflow-auto pt-[6%] pb-12 mx-auto flex max-w-xl flex-col items-center gap-2 px-4 text-center text-sm text-muted">
            {doc.components.length === 0 && (
              <a href="#/components" className="pointer-events-auto font-medium text-accent-strong hover:underline">
                {t("flowsheet.start_components")}
              </a>
            )}
            <p>{t(phone ? "phone.empty" : "flowsheet.empty_canvas")}</p>
            <GoalGallery />
          </div>
        )}
      </div>
      {!zen && (!empty || inputCheck || (run.state === "done" && run.preflight)) && (!phone || dockOpen) && <Dock issues={issues} />}
      {phone && <PhoneTools selection={selection} bind={bind} target={target} readOnly={readOnly} focus={zen}
        table={dockOpen} goal={!!goal} find={find(t("phone.find"))}
        onAdd={() => { setTab("palette"); showRight(true); }}
        onTable={commandButton(commands.dock, undefined, undefined).onClick}
        onGoal={() => { setTab("properties"); showRight(true); }}
        onMenu={(e) => selection && (selection.kind === "unit" ? unitMenu : streamMenu)(e, selection.id)}
        onClear={() => select([])} />}
      </div>
      {right && !zen && <>
        {!compact && <PanelGrip side="right" />}
        {layersOpen ? <div className="side-dock flex w-[var(--opd-sidepanel-w)] shrink-0 flex-col bg-surface">
          <DrawingPanel selection={selection} picked={noted} onPick={pickNote} onAdd={(kind) => createNote(kind)} onClose={() => setLayersOpen(false)} />
        </div> : !selection && !group.length && blocks.length === 1 && subOf(doc, blocks[0]) ? <div className="side-dock flex w-[var(--opd-sidepanel-w)] shrink-0 flex-col bg-surface">
          <SubPanel sub={subOf(doc, blocks[0])!} kept={kept?.id === blocks[0] ? kept.ok : undefined} onKeep={() => keep(blocks[0])} readOnly={readOnly || fixed.equipment} onOpen={() => enter(blocks[0])} onDissolve={() => dissolve(blocks[0])} />
        </div> : pidMode ? <div className="side-dock flex w-[var(--opd-sidepanel-w)] shrink-0 flex-col bg-surface">
          <PidPanel selection={selection} picked={picked} onPick={pick} />
        </div> : <RightPanel tab={tab} onTab={setTab} readOnly={readOnly} onAdd={(type) => { addTile(type); if (compact) dismiss(); }}>
          <SidePanel selection={selection} issues={issues} onDeleted={() => { select([]); if (compact) dismiss(); }} />
        </RightPanel>}
      </>}
      {menu && <ContextMenu menu={menu} onClose={closeMenu} />}
      {settings && <SettingsWindow target={settings} issues={issues} onClose={closeSettings} onTab={(tab) => setSettings({ ...settings, tab })} />}
    </div>
  );
}
