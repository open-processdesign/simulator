import { useSyncExternalStore } from "react";
/** Stream values that can be shown beside the stream number on the flowsheet. */
export const OVERLAYS = ["temperature", "pressure", "molar_flow", "vapor_fraction"];
export const DOCK_TABS = ["streams", "units", "messages", "diagnostics"];
/** How equipment symbols are drawn (D067). */
export const SYMBOL_STYLES = ["bands", "gloss", "flat"];
export const DEFAULT_STYLE = "bands";
export const WORKSPACE_KEY = "opd.workspace";
export const DOCK_MIN = 96;
export const DOCK_MAX = 560;
export const DEFAULT_WORKSPACE = {
    dockTop: false, snap: false, map: false, leftWidth: 258, rightWidth: 336,
    overlays: ["temperature", "pressure"], names: true, grid: true,
    navOpen: true, sideTab: "inputs", dockTab: "streams", dockOpen: true, dockHeight: 210,
    symbolStyle: DEFAULT_STYLE, colors: {}, feedBasis: "mole", hiddenRows: [],
};
export function clampPanel(value, side) {
    return Math.max(side === "left" ? 224 : 304, Math.min(side === "left" ? 380 : 480, Number.isFinite(value) ? value : DEFAULT_WORKSPACE[side === "left" ? "leftWidth" : "rightWidth"]));
}
function stored() {
    try {
        const saved = JSON.parse(window.localStorage.getItem(WORKSPACE_KEY) ?? "{}");
        const next = { ...DEFAULT_WORKSPACE, ...saved };
        return {
            ...next,
            leftWidth: clampPanel(next.leftWidth, "left"),
            rightWidth: clampPanel(next.rightWidth, "right"),
            overlays: Array.isArray(next.overlays) ? OVERLAYS.filter((o) => next.overlays.includes(o)) : DEFAULT_WORKSPACE.overlays,
            dockTab: DOCK_TABS.includes(next.dockTab) ? next.dockTab : "streams",
            dockHeight: clampDock(Number(next.dockHeight)),
            symbolStyle: SYMBOL_STYLES.includes(next.symbolStyle) ? next.symbolStyle : DEFAULT_STYLE,
            feedBasis: next.feedBasis === "mass" ? "mass" : "mole",
            hiddenRows: Array.isArray(next.hiddenRows) ? next.hiddenRows : [],
            colors: next.colors && typeof next.colors === "object" ? next.colors : {},
        };
    }
    catch {
        return DEFAULT_WORKSPACE;
    }
}
export const clampDock = (h) => Number.isFinite(h) ? Math.min(DOCK_MAX, Math.max(DOCK_MIN, Math.round(h))) : DEFAULT_WORKSPACE.dockHeight;
let current = stored();
const listeners = new Set();
export function setWorkspace(patch) {
    current = { ...current, ...patch };
    try {
        window.localStorage.setItem(WORKSPACE_KEY, JSON.stringify(current));
    }
    catch {
        // storage blocked: the arrangement lasts for this visit
    }
    listeners.forEach((l) => l());
}
export const getWorkspace = () => current;
export function useWorkspace() {
    return useSyncExternalStore((l) => { listeners.add(l); return () => listeners.delete(l); }, () => current);
}
