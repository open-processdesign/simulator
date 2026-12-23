import { PanelLeft, PanelRight, Maximize2, Network, X } from "lucide-react";
import { PanelGrip } from "./PanelGrip";
import { QuickFind } from "./QuickFind";
import { arrange } from "./arrange";
import { STEPS } from "@/steps";
import { DEFAULT_WORKSPACE } from "@/state/workspace";
import { symbolKey } from "./icons";
import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent } from "react";
import {
  Background, MiniMap, Controls, MarkerType, ReactFlow, ReactFlowProvider, useReactFlow,
  type Connection, type Edge, type NodeChangeset, type EdgeChangeset,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useTranslation } from "react-i18next";
import { useFlowsheet } from "@/state/FlowsheetProvider";
import { canConnect, defaultPosition } from "@/state/flowsheet";
import { copyUnits, pasteUnits, type Clip } from "@/state/clipboard";
import { commandKey } from "@/lib/shortcuts";
import { DRAG_TYPE } from "./Palette";
import { Dock } from "./Dock";
import { LeftPanel } from "./LeftPanel";
import { StreamEdge, type StreamEdgeType } from "./StreamEdge";
import { TitleBlock } from "./TitleBlock";
import { GoalGallery } from "@/goals/DesignGoals";
import { SidePanel } from "./SidePanel";
import { useSelection } from "@/state/SelectionProvider";
import { useRun } from "@/state/RunProvider";
import { UnitActions, type Anchor } from "./UnitActions";
import { setWorkspace, useWorkspace } from "@/state/workspace";
import { formatNumber } from "@/lib/format";
import { useUnits } from "@/units/UnitSetProvider";
import { UnitNode, type UnitNodeType } from "./UnitNode";
import { unitStatus, useIssues } from "./useIssues";

const NODE_TYPES = { unit: UnitNode };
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
  const { overlays, grid, snap, map, leftWidth, rightWidth } = useWorkspace();
  const [compact, setCompact] = useState(() => window.matchMedia?.("(max-width: 1079px)").matches ?? false);
  const [left, showLeft] = useState(!compact);
  const [right, showRight] = useState(!compact);
  const [zen, setZen] = useState(false);
  const [zoom, setZoom] = useState(1);
  const dismiss = () => { showLeft(false); showRight(false); };
  const reveal = () => { setZen(false); showRight(true); if (compact) showLeft(false); };
  useEffect(() => {
    const resize = () => {
      const narrow = innerWidth < 1080;
      if (narrow !== compact) { setCompact(narrow); showLeft(!narrow); showRight(!narrow); }
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !document.querySelector("dialog[open]")) {
        setZen(false);
        if (compact) dismiss();
      }
    };
    window.addEventListener("resize", resize);
    window.addEventListener("keydown", escape);
    return () => {
      window.removeEventListener("resize", resize);
      window.removeEventListener("keydown", escape);
    };
  }, [compact]);
  const units = useUnits();
  const lang = i18n.resolvedLanguage;
  const { doc, dispatch, readOnly: shared } = useFlowsheet();
  const readOnly = shared || !!doc.assignment; // structure is fixed in a shared view and in an assignment
  const issues = useIssues(doc);
  const flow = useReactFlow();
  const wrapper = useRef<HTMLDivElement>(null);
  const { selection, setSelection } = useSelection();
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

  // React Flow keeps its own node/edge arrays (drag positions, selection, sizes);
  // they are rebuilt from the OPD document whenever the document changes.
  const [nodes, setNodes] = useState<UnitNodeType[]>([]);
  const [edges, setEdges] = useState<StreamEdgeType[]>([]);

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
          selected: selection ? selection.kind === "unit" && selection.id === u.id : group.includes(u.id),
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
          data: { values: overlayValues(s.id), onSelect: () => setSelection({ kind: "stream", id: s.id }) },
          selected: active,
          style: { stroke, strokeWidth: active ? 2.5 : 1.75 },
          markerEnd: { type: MarkerType.ArrowClosed, width: 12, height: 12, color: stroke },
        };
      }),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `units` is rebuilt on each render; its set decides
  }, [doc, issues, results, selection, group, overlays, units.set, lang]);

  const onNodesChange = useCallback((changes: NodeChangeset<UnitNodeType>) => setNodes((n) => changes.applyTo(n)), []);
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
    (unitType: string, position?: { x: number; y: number }) => {
      let pos = position;
      if (!pos) {
        const rect = wrapper.current?.getBoundingClientRect();
        const center = rect ? flow.screenToFlowPosition({ x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 }) : { x: 200, y: 150 };
        const n = doc.units.length % 6;
        pos = { x: center.x - 48 + n * 24, y: center.y - 32 + n * 24 };
      }
      // The palette names a subtype as `type.subtype`.
      const [type, symbol] = unitType.split(".");
      dispatch({ type: "add_unit", unitType: type, symbol, x: snap ? Math.round(pos.x / 16) * 16 : Math.round(pos.x), y: snap ? Math.round(pos.y / 16) * 16 : Math.round(pos.y) });
    },
    [dispatch, doc.units.length, flow, snap],
  );

  const onDrop = (e: DragEvent) => {
    const unitType = e.dataTransfer.getData(DRAG_TYPE);
    if (!unitType) return;
    e.preventDefault();
    const p = flow.screenToFlowPosition({ x: e.clientX, y: e.clientY });
    addUnit(unitType, { x: p.x - 48, y: p.y - 32 });
  };

  useEffect(() => {
    if (readOnly) return;
    const onKey = (e: KeyboardEvent) => {
      const key = commandKey(e);
      if (e.shiftKey || (key !== "c" && key !== "v" && key !== "d")) return;
      let clip = clipboard;
      if (key !== "v") {
        if (key === "c" && window.getSelection()?.toString()) return; // text on the page is copied as usual
        const chosen = nodes.filter((n) => n.selected).map((n) => n.id);
        clip = copyUnits(doc, chosen);
        if (!clip) return;
      }
      if (!clip) return;
      e.preventDefault();
      if (key === "c") {
        clipboard = clip;
        pastes = 0;
        return;
      }
      const offset = PASTE_STEP * (key === "v" ? ++pastes : 1);
      const { ids } = pasteUnits(doc, clip, offset);
      dispatch({ type: "paste", clip, offset });
      select(ids);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [readOnly, nodes, doc, dispatch, select]);

  const [menu, setMenu] = useState<Anchor | null>(null);
  const closeMenu = useCallback(() => setMenu(null), []);
  const active = selection?.kind === "unit" ? doc.units.find(u => u.id === selection.id) : undefined;
  useEffect(() => {
    if (selection && (selection.kind !== "unit" || selection.id !== localPick.current)) reveal();
    localPick.current = null;
  }, [selection]);
  const inspect = (id: string) => {
    reveal();
    select([id]);
    setWorkspace({ sideTab: "inputs" });
    requestAnimationFrame(() => {
      const panel = document.querySelector<HTMLElement>("[data-inspector]");
      if (!panel) return;
      panel.scrollTop = 0;
      (panel.querySelector<HTMLElement>("[data-specs] :is(input, select, textarea):enabled") ?? panel).focus();
    });
  };

  const fit = useCallback(() => {
    void flow.fitView({ padding: 0.14, maxZoom: 1 }).then(() => setZoom(flow.getZoom()));
  }, [flow]);
  // React Flow can finish the first fit before the draft or a gallery example has nodes.
  const populated = nodes.length > 1;
  useEffect(() => {
    if (!populated) return;
    let frame = 0;
    let timer = 0;
    const resize = () => {
      clearTimeout(timer);
      timer = window.setTimeout(fit, 70);
    };
    const observer = new ResizeObserver(resize);
    if (wrapper.current) observer.observe(wrapper.current);
    frame = requestAnimationFrame(() => { frame = requestAnimationFrame(fit); });
    return () => {
      observer.disconnect();
      clearTimeout(timer);
      cancelAnimationFrame(frame);
    };
  }, [populated, fit]);
  const autoLayout = () => {
    if (readOnly) return;
    const points = arrange(doc);
    for (const point of points) dispatch({ type: "move_unit", ...point });
    const width = Math.max(...points.map(p => p.x)) + 160;
    const height = Math.max(...points.map(p => p.y)) + 160;
    void flow.fitBounds({ x: 0, y: 0, width, height }, { padding: 0.08 });
  };
  const toggleLeft = () => { setZen(false); showLeft(!left || zen); if (compact) showRight(false); };
  const toggleRight = () => { setZen(false); showRight(!right || zen); if (compact) showLeft(false); };
  const empty = useMemo(() => doc.units.length === 0, [doc.units.length]);

  return (
    <div className="studio flex h-full min-h-0" data-focus={zen}
      style={{ "--opd-palette-w": leftWidth + "px", "--opd-sidepanel-w": rightWidth + "px" } as React.CSSProperties}>
      <h1 className="sr-only">{t("pages.flowsheet.title")}</h1>
      {compact && (left || right) && !zen && <button className="drawer-mask" aria-label={t("studio.close")} onClick={dismiss}>
        <X size={21} className={left ? "absolute right-2 top-3" : "absolute left-2 top-3"} />
      </button>}
      {left && !zen && <>
        <LeftPanel issues={issues} onAdd={type => { addUnit(type); if (compact) dismiss(); }} readOnly={readOnly} />
        {!compact && <PanelGrip side="left" />}
      </>}
      <div className="relative flex min-w-0 flex-1 flex-col">
      <div className="drawing-bar" role="group" aria-label={t("studio.tools")}>
        <button aria-label={t("studio.left")} title={t("studio.left")} aria-pressed={left && !zen} onClick={toggleLeft}><PanelLeft size={16} /></button>
        <QuickFind commands={[
          { label: t("studio.fit"), run: fit },
          { label: t("studio.focus"), run: () => setZen(!zen) },
          { label: t("studio.left"), run: toggleLeft },
          { label: t("studio.right"), run: toggleRight },
          ...(!readOnly && !empty ? [{ label: t("studio.arrange"), run: autoLayout }] : []),
          { label: t("studio.reset"), run: () => {
            const { colors, symbolStyle, ...layout } = DEFAULT_WORKSPACE;
            setWorkspace(layout); setZen(false); showLeft(!compact); showRight(!compact);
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
        <div className="min-w-0 flex-1 overflow-hidden">
      {(!active || menu) && <span className="truncate px-2 text-xs text-muted">{t("equipmentActions.hint")}</span>}
      {active && <UnitActions label={active.label ? active.id + " · " + active.label : active.id}
        anchor={menu?.id === active.id ? menu : null} close={closeMenu} readOnly={readOnly}
        inspect={() => inspect(active.id)}
        duplicate={() => {
          const clip = copyUnits(doc, [active.id]);
          if (!clip || readOnly) return;
          let offset = 144;
          const origin = nodes.find(n => n.id === active.id)?.position;
          while (origin && nodes.some(n => Math.abs(n.position.x - origin.x - offset) < 112
            && Math.abs(n.position.y - origin.y - offset) < 112)) offset += 144;
          dispatch({ type: "paste", clip, offset });
          select(pasteUnits(doc, clip, offset).ids);
        }}
        remove={() => {
          if (readOnly) return;
          dispatch({ type: "remove_unit", id: active.id });
          select([]);
        }} />}
        </div>
        {!readOnly && !empty && <button aria-label={t("studio.arrange")} title={t("studio.arrange")} onClick={autoLayout}><Network size={16} /></button>}
        <button className="num" aria-label={t("studio.fit")} title={t("studio.fit")} onClick={fit}>{Math.round(zoom * 100)}%</button>
        <button title={t("studio.focus")} aria-label={t("studio.focus")} aria-pressed={zen} onClick={() => setZen(!zen)}>
          {zen ? <X size={16} /> : <Maximize2 size={16} />}
        </button>
        <button title={t("studio.right")} aria-label={t("studio.right")} aria-pressed={right && !zen} onClick={toggleRight}><PanelRight size={16} /></button>
      </div>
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
      >
        <ReactFlow<UnitNodeType, StreamEdgeType>
          nodes={nodes}
          edges={edges}
          nodeTypes={NODE_TYPES}
          edgeTypes={EDGE_TYPES}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onNodeDragStop={(_, node, moved) => (moved.length ? moved : [node]).forEach((n) =>
            dispatch({ type: "move_unit", id: n.id, x: Math.round(n.position.x), y: Math.round(n.position.y) }))}
          onConnect={(c) => dispatch({ type: "connect", ...toEndpoints(c) })}
          isValidConnection={isValidConnection}
          onNodesDelete={(deleted) => deleted.forEach((n) => dispatch({ type: "remove_unit", id: n.id }))}
          onEdgesDelete={(deleted) => deleted.forEach((e) => dispatch({ type: "remove_stream", id: e.id }))}
          onNodeDoubleClick={(_, node) => inspect(node.id)}
          onNodeContextMenu={(event, node) => {
            event.preventDefault();
            select([node.id]);
            setMenu({ id: node.id, x: event.clientX, y: event.clientY });
          }}
          onNodeClick={(e, node) => {
            const before = selection?.kind === "unit" ? [selection.id] : group;
            select(!(e.ctrlKey || e.metaKey) ? [node.id]
              : before.includes(node.id) ? before.filter((id) => id !== node.id) : [...before, node.id]);
          }}
          onEdgeClick={(_, edge) => { reveal(); setSelection({ kind: "stream", id: edge.id }); }}
          snapToGrid={snap}
          snapGrid={[16, 16]}
          onSelectionEnd={() => {
            const ids = flow.getNodes().filter(n => n.selected).map(n => n.id);
            select(ids);
          }}
          onMoveEnd={(_, viewport) => setZoom(viewport.zoom)}
          onPaneClick={() => select([])}
          deleteKeyCode={readOnly ? null : DELETE_KEYS}
          nodesDraggable={!shared}
          nodesConnectable={!readOnly}
          fitView
          fitViewOptions={{ maxZoom: 1, padding: 0.12 }}
          minZoom={0.05}
          maxZoom={2}
          proOptions={{ hideAttribution: false }}
        >
          {grid && <Background gap={16} size={1} color="var(--opd-border-strong)" />}
          <Controls showInteractive={false} />
          {map && !empty && <MiniMap pannable zoomable ariaLabel={t("studio.map")} nodeColor="var(--opd-accent)" />}
        </ReactFlow>
        {!empty && <TitleBlock solved={!!results} />}
        {empty && (
          <div className="absolute inset-x-0 top-0 bottom-0 overflow-auto pt-[6%] pb-12 mx-auto flex max-w-xl flex-col items-center gap-2 px-4 text-center text-sm text-muted">
            {doc.components.length === 0 && (
              <a href="#/components" className="pointer-events-auto font-medium text-accent hover:underline">
                {t("flowsheet.start_components")}
              </a>
            )}
            <p>{t("flowsheet.empty_canvas")}</p>
            <GoalGallery />
          </div>
        )}
      </div>
      {!zen && !empty && <Dock issues={issues} />}
      </div>
      {right && !zen && <>
        {!compact && <PanelGrip side="right" />}
        <SidePanel selection={selection} issues={issues} onDeleted={() => { select([]); if (compact) dismiss(); }} />
      </>}
    </div>
  );
}
