import { useSyncExternalStore } from "react";
let current = { actions: null, focus: false };
const listeners = new Set();
export function setCanvas(patch) {
    current = { ...current, ...patch };
    listeners.forEach((l) => l());
}
export function useCanvas() {
    return useSyncExternalStore((l) => { listeners.add(l); return () => listeners.delete(l); }, () => current);
}
