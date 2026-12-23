import { useSyncExternalStore } from "react";
import type { Family } from "@/flowsheet/equipment";

/** Stream values that can be shown beside the stream number on the flowsheet. */
export const OVERLAYS = ["temperature", "pressure", "molar_flow", "vapor_fraction"] as const;
export type Overlay = (typeof OVERLAYS)[number];
export const DOCK_TABS = ["streams", "units", "messages"] as const;
export type DockTab = (typeof DOCK_TABS)[number];

/** How equipment symbols are drawn (D067). */
export const SYMBOL_STYLES = ["bands", "gloss", "flat", "metal", "outline"] as const;
export type SymbolStyle = (typeof SYMBOL_STYLES)[number];
export const DEFAULT_STYLE: SymbolStyle = "bands";

/** How the workspace is arranged. Kept per browser; never part of the OPD document. */
export interface Workspace {
  overlays: Overlay[];
  names: boolean;
  grid: boolean;
  leftTab: "palette" | "explorer";
  sideTab: "inputs" | "results";
  dockTab: DockTab;
  dockOpen: boolean;
  dockHeight: number;
  symbolStyle: SymbolStyle;
  /** Equipment family colours the user changed (#rrggbb). */
  colors: Partial<Record<Family, string>>;
}

export const WORKSPACE_KEY = "opd.workspace";
export const DOCK_MIN = 96;
export const DOCK_MAX = 560;
export const DEFAULT_WORKSPACE: Workspace = {
  overlays: ["temperature", "pressure"], names: true, grid: true,
  leftTab: "palette", sideTab: "inputs", dockTab: "streams", dockOpen: true, dockHeight: 210,
  symbolStyle: DEFAULT_STYLE, colors: {},
};

function stored(): Workspace {
  try {
    const saved = JSON.parse(window.localStorage.getItem(WORKSPACE_KEY) ?? "{}") as Partial<Workspace>;
    const next = { ...DEFAULT_WORKSPACE, ...saved };
    return {
      ...next,
      overlays: Array.isArray(next.overlays) ? OVERLAYS.filter((o) => next.overlays.includes(o)) : DEFAULT_WORKSPACE.overlays,
      dockTab: DOCK_TABS.includes(next.dockTab) ? next.dockTab : "streams",
      dockHeight: clampDock(Number(next.dockHeight)),
      symbolStyle: SYMBOL_STYLES.includes(next.symbolStyle) ? next.symbolStyle : DEFAULT_STYLE,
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
