import { useSyncExternalStore } from "react";

/** The browser's own offer to install a site; Safari has none. */
interface InstallPrompt extends Event { prompt(): Promise<unknown> }

interface Offline {
  /** Everything needed without a network is on this device. */
  ready: boolean;
  online: boolean;
  installed: boolean;
  install: (() => void) | null;
}

const isInstalled = () => typeof matchMedia === "function" && matchMedia("(display-mode: standalone)").matches;

let current: Offline = { ready: false, online: navigator.onLine, installed: isInstalled(), install: null };
const listeners = new Set<() => void>();
const set = (patch: Partial<Offline>) => { current = { ...current, ...patch }; listeners.forEach((l) => l()); };

window.addEventListener("online", () => set({ online: true }));
window.addEventListener("offline", () => set({ online: false }));
window.addEventListener("appinstalled", () => set({ installed: true, install: null }));
window.addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();
  set({ install: () => { set({ install: null }); void (event as InstallPrompt).prompt(); } });
});

export const useOffline = () => useSyncExternalStore((l) => { listeners.add(l); return () => listeners.delete(l); }, () => current);

const worker = import.meta.env.PROD && "serviceWorker" in navigator;

/** Called when the page starts. Development runs without a service worker. */
export function registerServiceWorker() {
  if (worker) void navigator.serviceWorker.register("./sw.js").catch(() => {});
}

/** The engine is on this device; with the app's own files, nothing more is needed. */
export function engineKept() {
  if (!worker) return;
  void navigator.serviceWorker.ready.then(() => {
    // The first visit loads its texts before the service worker is there; asking again puts them into its cache.
    const texts = performance.getEntriesByType("resource").find(({ name }) => name.includes(`/assets/${document.documentElement.lang}-`));
    if (texts) void fetch(texts.name).catch(() => {});
    set({ ready: true });
    // An installed app may ask to be left out when the browser clears space; a page would show a question.
    if (isInstalled()) void navigator.storage?.persist?.();
  });
}
