import { afterEach, expect, it, vi } from "vitest";
import { keepEngine } from "./engineCache";

afterEach(() => vi.unstubAllGlobals());

it("keeps what the engine loaded or may ask for, and drops what an earlier version kept (T1305)", async () => {
  const stored = new Set(["https://cdn/py/a.wasm", "https://site/engine/opd-old.zip", "https://bytecode.invalid/1"]);
  const cache = {
    match: async (url: string) => (stored.has(url) ? {} : undefined),
    addAll: vi.fn(async (urls: string[]) => urls.forEach((u) => stored.add(u))),
    keys: async () => [...stored].map((url) => ({ url })),
    delete: async (url: string) => stored.delete(url),
  };
  vi.stubGlobal("caches", { open: async () => cache });
  const entries = ["https://cdn/py/a.wasm", "https://site/engine/opd-new.zip", "https://elsewhere/x.js"].map((name) => ({ name }));
  vi.spyOn(performance, "getEntriesByType").mockReturnValue(entries as unknown as PerformanceEntryList);
  expect(await keepEngine("engine", ["https://cdn/py/", "https://site/engine/"], ["https://site/engine/names.zip"])).toBe(true);
  expect(cache.addAll).toHaveBeenCalledWith(["https://site/engine/opd-new.zip", "https://site/engine/names.zip"]);
  expect([...stored].sort()).toEqual(["https://cdn/py/a.wasm", "https://site/engine/names.zip", "https://site/engine/opd-new.zip"]);

  // No room: nothing is dropped.
  cache.addAll.mockRejectedValueOnce(new Error("quota"));
  expect(await keepEngine("engine", ["https://cdn/py/"], ["https://site/engine/names-2.zip"])).toBe(false);
  expect(stored.size).toBe(3);
});
