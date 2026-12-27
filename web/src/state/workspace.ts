import { useSyncExternalStore } from "react";
import type { Family } from "@/flowsheet/equipment";
import { DEFAULT_MARGINS, type Margins } from "@/results/documents";

/** Stream values that can be shown beside the stream number on the flowsheet. */
export const OVERLAYS = ["temperature", "pressure", "molar_flow", "vapor_fraction"] as const;
export type Overlay = (typeof OVERLAYS)[number];
export const DOCK_TABS = ["streams", "units", "messages", "diagnostics"] as const;
export type DockTab = (typeof DOCK_TABS)[number];

/** How equipment symbols are drawn (D067). */
export const SYMBOL_STYLES = ["bands", "gloss", "flat"] as const;
export type SymbolStyle = (typeof SYMBOL_STYLES)[number];
export const DEFAULT_STYLE: SymbolStyle = "bands";

/** How the workspace is arranged. Kept per browser; never part of the OPD document. */
export interface Workspace {
  overlays: Overlay[];
  names: boolean;
  /** Process flow diagram, or piping and instrumentation diagram (T271). */
  drawing: "pfd" | "pid";
  grid: boolean;
  snap: boolean;
  map: boolean;
  leftWidth: number;
  rightWidth: number;
  /** The left pane shows the tree, not only the strip of views. */
  navOpen: boolean;
  sideTab: "inputs" | "results";
  dockTop: boolean;
  dockTab: DockTab;
  dockOpen: boolean;
  dockHeight: number;
  symbolStyle: SymbolStyle;
  /** Feeds are entered in moles or in mass; files always hold moles. */
  feedBasis: "mole" | "mass";
  /** Rows left out of the stream table in Results. */
  hiddenRows: string[];
  /** Design margins of the equipment and line lists and the design report. */
  margins: Margins;
  /** Parts left out of the design report (T285). */
  hiddenParts: string[];
  /** Rules of the advice that stay silent (T1430). */
  hiddenRules: string[];
  /** Equipment family colours the user changed (#rrggbb). */
  colors: Partial<Record<Family, string>>;
}

export const WORKSPACE_KEY = "opd.workspace";
export const DOCK_MIN = 96;
export const DOCK_MAX = 560;
export const DEFAULT_WORKSPACE: Workspace = {
  dockTop: false, snap: false, map: false, leftWidth: 258, rightWidth: 336,
  overlays: ["temperature", "pressure"], names: true, drawing: "pfd", grid: true,
  navOpen: true, sideTab: "inputs", dockTab: "streams", dockOpen: true, dockHeight: 210,
  symbolStyle: DEFAULT_STYLE, colors: {}, feedBasis: "mole", hiddenRows: [],
  margins: DEFAULT_MARGINS, hiddenParts: [], hiddenRules: [],
};

export function clampPanel(value: number, side: "left" | "right") {
  return Math.max(side === "left" ? 224 : 304, Math.min(side === "left" ? 380 : 480,
    Number.isFinite(value) ? value : DEFAULT_WORKSPACE[side === "left" ? "leftWidth" : "rightWidth"]));
}

function stored(): Workspace {
  try {
    const saved = JSON.parse(window.localStorage.getItem(WORKSPACE_KEY) ?? "{}") as Partial<Workspace>;
    const next = { ...DEFAULT_WORKSPACE, ...saved };
    return {
      ...next,
      leftWidth: clampPanel(next.leftWidth, "left"),
      rightWidth: clampPanel(next.rightWidth, "right"),
      overlays: Array.isArray(next.overlays) ? OVERLAYS.filter((o) => next.overlays.includes(o)) : DEFAULT_WORKSPACE.overlays,
      dockTab: DOCK_TABS.includes(next.dockTab) ? next.dockTab : "streams",
      dockHeight: clampDock(Number(next.dockHeight)),
      symbolStyle: SYMBOL_STYLES.includes(next.symbolStyle) ? next.symbolStyle : DEFAULT_STYLE,
      drawing: next.drawing === "pid" ? "pid" : "pfd",
      feedBasis: next.feedBasis === "mass" ? "mass" : "mole",
      hiddenRows: Array.isArray(next.hiddenRows) ? next.hiddenRows : [],
      margins: Object.fromEntries(Object.entries(DEFAULT_MARGINS).map(([key, value]) => {
        const own = Number(saved.margins?.[key as keyof Margins] ?? value);
        return [key, Number.isFinite(own) ? own : value];
      })) as unknown as Margins,
      hiddenParts: Array.isArray(next.hiddenParts) ? next.hiddenParts : [],
      hiddenRules: Array.isArray(next.hiddenRules) ? next.hiddenRules : [],
      colors: next.colors && typeof next.colors === "object" ? next.colors : {},
    };
  } catch {
    return DEFAULT_WORKSPACE;
  }
}

export const clampDock = (h: number) =>
  Number.isFinite(h) ? Math.min(DOCK_MAX, Math.max(DOCK_MIN, Math.round(h))) : DEFAULT_WORKSPACE.dockHeight;

let current = stored();
const listeners = new Set<() => void>();

export function setWorkspace(patch: Partial<Workspace>) {
  current = { ...current, ...patch };
  try {
    window.localStorage.setItem(WORKSPACE_KEY, JSON.stringify(current));
  } catch {
    // storage blocked: the arrangement lasts for this visit
  }
  listeners.forEach((l) => l());
}

export const getWorkspace = () => current;

export function useWorkspace(): Workspace {
  return useSyncExternalStore((l) => { listeners.add(l); return () => listeners.delete(l); }, () => current);
}
