import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { CommandId } from "./commandSearch";
import { commands } from "./commands";
import { matchesCommandKey } from "./shortcuts";

const KEY = "opd.commands";

async function load() {
  vi.resetModules();
  return import("./commandPrefs");
}

beforeEach(() => {
  window.localStorage.clear();
  vi.restoreAllMocks();
});

describe("command lookup", () => {
  it("finds top-level and charts.<key> commands without using the prototype", async () => {
    const prefs = await load();
    expect(prefs.findCommand("run")?.name).toBe(commands.run.name);
    expect(prefs.findCommand("charts.pin")?.name).toBe(commands.charts.pin.name);
    expect(prefs.findCommand("charts")).toBeUndefined();
    expect(prefs.findCommand("constructor")).toBeUndefined();
    expect(prefs.findCommand("toString")).toBeUndefined();
    expect(prefs.findCommand("__proto__")).toBeUndefined();
    expect(prefs.isCommandId("charts.pin")).toBe(true);
    expect(prefs.isCommandId("constructor")).toBe(false);
    expect(prefs.keysOf("constructor" as CommandId)).toEqual([]);
  });
});

describe("storage loading and recovery", () => {
  it("returns defaults for missing, broken or wrong-version JSON", async () => {
    const empty = await load();
    expect(empty.getPrefs()).toEqual({ version: 1, quick: [], keys: {} });

    window.localStorage.setItem(KEY, "{not json");
    expect((await load()).getPrefs()).toEqual({ version: 1, quick: [], keys: {} });

    window.localStorage.setItem(KEY, JSON.stringify({ version: 2, quick: ["run"], keys: { run: "Ctrl+Shift+8" } }));
    expect((await load()).getPrefs()).toEqual({ version: 1, quick: [], keys: {} });

    window.localStorage.setItem(KEY, JSON.stringify(["run"]));
    expect((await load()).getPrefs()).toEqual({ version: 1, quick: [], keys: {} });
  });

  it("drops only bad entries, unknown ids, prototype keys and entries beyond 8", async () => {
    const raw = '{"version":1,"quick":["save","unknown","constructor","__proto__",123,"run","run","solver","grid","names","snap","map","explorer","dock","pfd","pid"],"keys":{"constructor":"Ctrl+E","__proto__":"Ctrl+Shift+8","unknown":"Ctrl+M","bad":123,"invalid":"Ctrl+Alt+G","reserved":"Ctrl+N","run":"ctrl+shift+8","solver":"Ctrl+Shift+8","charts.pin":"f8"}}';
    window.localStorage.setItem(KEY, raw);
    const prefs = await load();
    expect(prefs.getPrefs()).toEqual({
      version: 1,
      quick: ["run", "solver", "grid", "names", "snap", "map", "explorer", "dock"],
      keys: { run: "Ctrl+Shift+8", "charts.pin": "F8" },
    });
  });

  it("handles wrong field types independently", async () => {
    window.localStorage.setItem(KEY, JSON.stringify({ version: 1, quick: "run", keys: [] }));
    expect((await load()).getPrefs()).toEqual({ version: 1, quick: [], keys: {} });

    window.localStorage.setItem(KEY, JSON.stringify({ version: 1, quick: ["run"], keys: null }));
    expect((await load()).getPrefs()).toEqual({ version: 1, quick: ["run"], keys: {} });
  });

  it("resolves freed defaults and cascading clashes when loading stored keys", async () => {
    window.localStorage.setItem(KEY, JSON.stringify({
      version: 1,
      quick: [],
      keys: { redo: "Ctrl+Shift+8", run: "Ctrl+Y" },
    }));
    const freed = await load();
    expect(freed.getPrefs().keys).toEqual({ redo: "Ctrl+Shift+8", run: "Ctrl+Y" });

    window.localStorage.setItem(KEY, JSON.stringify({
      version: 1,
      quick: [],
      keys: { redo: "Ctrl+C", run: "Ctrl+Y" },
    }));
    const cascaded = await load();
    expect(cascaded.getPrefs().keys).toEqual({});
    expect(cascaded.keysOf("find")).toEqual(["Ctrl+K"]);
    expect(cascaded.keysOf("run")).toEqual([]);
  });

  it("survives localStorage throwing on getItem and keeps choices in memory when setItem throws", async () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("blocked"); });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("blocked"); });
    const prefs = await load();
    expect(prefs.getPrefs()).toEqual({ version: 1, quick: [], keys: {} });
    expect(prefs.pin("run")).toBeUndefined();
    expect(prefs.setKey("run", "Ctrl+Shift+8")).toBeUndefined();
    expect(prefs.getPrefs()).toEqual({ version: 1, quick: ["run"], keys: { run: "Ctrl+Shift+8" } });
    expect(prefs.keysOf("run")).toEqual(["Ctrl+Shift+8"]);
  });
});

describe("quick access", () => {
  it("enforces fixed items, duplicates, limit of 8, move, unpin and resetQuick", async () => {
    const prefs = await load();
    expect(prefs.FIXED_QUICK).toEqual(["save", "undo", "redo"]);
    expect(prefs.pin("save")).toBe("fixed");
    expect(prefs.pin("undo")).toBe("fixed");
    expect(prefs.pin("redo")).toBe("fixed");

    const ids: CommandId[] = ["run", "solver", "grid", "names", "snap", "map", "explorer", "charts.pin"];
    for (const id of ids) expect(prefs.pin(id)).toBeUndefined();
    expect(prefs.pin("run")).toBe("already");
    expect(prefs.pin("dock")).toBe("full");
    expect(prefs.getPrefs().quick).toEqual(ids);

    prefs.move("run", -1);
    expect(prefs.getPrefs().quick[0]).toBe("run");
    prefs.move("charts.pin", 1);
    expect(prefs.getPrefs().quick[7]).toBe("charts.pin");
    prefs.move("run", 1);
    expect(prefs.getPrefs().quick.slice(0, 2)).toEqual(["solver", "run"]);
    prefs.unpin("map");
    prefs.unpin("dock");
    expect(prefs.getPrefs().quick).toHaveLength(7);

    expect(JSON.parse(window.localStorage.getItem(KEY) ?? "{}")).toEqual(prefs.getPrefs());
    prefs.setKey("run", "Ctrl+Shift+8");
    prefs.resetQuick();
    expect(prefs.getPrefs()).toEqual({ version: 1, quick: [], keys: { run: "Ctrl+Shift+8" } });
  });
});

describe("combinationOf", () => {
  it("formats allowed combinations to match shortcuts.ts including metaKey", async () => {
    const { combinationOf } = await load();
    const cases: Array<[KeyboardEvent, string]> = [
      [new KeyboardEvent("keydown", { key: "k", ctrlKey: true, shiftKey: true }), "Ctrl+Shift+K"],
      [new KeyboardEvent("keydown", { key: "k", metaKey: true }), "Ctrl+K"],
      [new KeyboardEvent("keydown", { key: "5", metaKey: true, shiftKey: true }), "Ctrl+Shift+5"],
      [new KeyboardEvent("keydown", { key: "F2" }), "F2"],
      [new KeyboardEvent("keydown", { key: "F4" }), "F4"],
      [new KeyboardEvent("keydown", { key: "f8" }), "F8"],
      [new KeyboardEvent("keydown", { key: "F10" }), "F10"],
    ];
    for (const [event, expected] of cases) {
      expect(combinationOf(event)).toBe(expected);
      expect(matchesCommandKey({ keys: [expected] }, event)).toBe(true);
    }
  });

  it("rejects Alt, lone letters, shift-only letters, lone modifiers and disallowed F-keys", async () => {
    const { combinationOf } = await load();
    const rejected = [
      { key: "k", ctrlKey: true, metaKey: false, shiftKey: false, altKey: true },
      { key: "F8", ctrlKey: false, metaKey: false, shiftKey: false, altKey: true },
      { key: "k", ctrlKey: false, metaKey: false, shiftKey: false, altKey: false },
      { key: "k", ctrlKey: false, metaKey: false, shiftKey: true, altKey: false },
      { key: "Control", ctrlKey: true, metaKey: false, shiftKey: false, altKey: false },
      { key: "Shift", ctrlKey: false, metaKey: false, shiftKey: true, altKey: false },
      { key: "Meta", ctrlKey: false, metaKey: true, shiftKey: false, altKey: false },
      { key: "Alt", ctrlKey: false, metaKey: false, shiftKey: false, altKey: true },
      { key: "F1", ctrlKey: false, metaKey: false, shiftKey: false, altKey: false },
      { key: "F5", ctrlKey: false, metaKey: false, shiftKey: false, altKey: false },
      { key: "F6", ctrlKey: false, metaKey: false, shiftKey: false, altKey: false },
      { key: "F7", ctrlKey: false, metaKey: false, shiftKey: false, altKey: false },
      { key: "F11", ctrlKey: false, metaKey: false, shiftKey: false, altKey: false },
      { key: "F12", ctrlKey: false, metaKey: false, shiftKey: false, altKey: false },
    ];
    for (const event of rejected) expect(combinationOf(event)).toBeNull();
  });
});

describe("shortcuts", () => {
  it("blocks browser-reserved combinations in any case except a command's own default", async () => {
    const prefs = await load();
    for (const key of [..."NTWRLPFHJDOUQAX0123456789"]) {
      expect(prefs.setKey("run", `Ctrl+${key}`)).toEqual({ reason: "reserved" });
      expect(prefs.setKey("run", `ctrl+${key.toLowerCase()}`)).toEqual({ reason: "reserved" });
    }
    for (const key of [..."NTWRIJCBPOQ", "Delete"]) {
      expect(prefs.setKey("run", `Ctrl+Shift+${key}`)).toEqual({ reason: "reserved" });
      expect(prefs.setKey("run", `ctrl+shift+${key.toLowerCase()}`)).toEqual({ reason: "reserved" });
    }
    for (const key of ["Ctrl+G", "Ctrl+K", "Ctrl+S", "F3", "F4", "F10", "Shift+F10"]) {
      expect(prefs.setKey("run", key)).toEqual({ reason: "reserved" });
    }
    expect(prefs.setKey("duplicate", "Ctrl+D")).toBeUndefined();
    expect(prefs.keysOf("duplicate")).toEqual(["Ctrl+D"]);
    expect(prefs.setKey("duplicate", "Ctrl+Shift+D")).toBeUndefined();
    expect(prefs.setKey("run", "Ctrl+D")).toEqual({ reason: "reserved" });
    expect(prefs.setKey("duplicate", "ctrl+d")).toBeUndefined();
    expect(prefs.keysOf("duplicate")).toEqual(["Ctrl+D"]);
  });

  it("rejects invalid combinations and unknown ids", async () => {
    const prefs = await load();
    expect(prefs.setKey("run", "K")).toEqual({ reason: "invalid" });
    expect(prefs.setKey("run", "Ctrl+Alt+G")).toEqual({ reason: "invalid" });
    expect(prefs.setKey("run", "F5")).toEqual({ reason: "invalid" });
    expect(prefs.setKey("run", "Ctrl+Ctrl+Shift+8")).toEqual({ reason: "invalid" });
    expect(prefs.setKey("run", "")).toEqual({ reason: "invalid" });
    expect(prefs.setKey("constructor" as CommandId, "Ctrl+Shift+8")).toEqual({ reason: "invalid" });
  });

  it("replaces only the first default, checks conflicts and frees replaced defaults", async () => {
    const prefs = await load();
    expect(prefs.setKey("run", "Ctrl+Y")).toEqual({ reason: "conflict", with: "redo" });
    expect(prefs.setKey("run", "Ctrl+Shift+Z")).toEqual({ reason: "conflict", with: "redo" });

    expect(prefs.setKey("redo", "Ctrl+Shift+8")).toBeUndefined();
    expect(prefs.keysOf("redo")).toEqual(["Ctrl+Shift+8", "Ctrl+Shift+Z", "Ctrl+Shift+Y"]);
    expect(prefs.setKey("solver", "Ctrl+Shift+8")).toEqual({ reason: "conflict", with: "redo" });
    expect(prefs.setKey("run", "Ctrl+Y")).toBeUndefined();
    expect(prefs.keysOf("run")).toEqual(["Ctrl+Y"]);
    expect(prefs.setKey("solver", "Ctrl+Shift+Z")).toEqual({ reason: "conflict", with: "redo" });

    // Clearing redo keeps run's explicit Ctrl+Y valid and avoids duplicate bindings.
    prefs.clearKey("redo");
    expect(prefs.keysOf("run")).toEqual(["Ctrl+Y"]);
    expect(prefs.keysOf("redo")).toEqual(["Ctrl+Shift+Z", "Ctrl+Shift+Y"]);

    prefs.pin("grid");
    prefs.resetKeys();
    expect(prefs.getPrefs()).toEqual({ version: 1, quick: ["grid"], keys: {} });
    expect(prefs.keysOf("redo")).toEqual(["Ctrl+Y", "Ctrl+Shift+Z", "Ctrl+Shift+Y"]);
    expect(prefs.keysOf("run")).toEqual([]);
  });
});

describe("usePrefs and storage event", () => {
  it("exposes a stable snapshot and follows other tabs through the storage event", async () => {
    const prefs = await load();
    const { result, rerender } = renderHook(() => prefs.usePrefs());
    const initial = result.current;
    rerender();
    expect(result.current).toBe(initial);

    act(() => { prefs.pin("run"); });
    const pinned = result.current;
    expect(pinned).not.toBe(initial);
    expect(pinned.quick).toEqual(["run"]);

    act(() => {
      window.dispatchEvent(new StorageEvent("storage", {
        key: "unrelated",
        newValue: JSON.stringify({ version: 1, quick: ["grid"], keys: {} }),
      }));
    });
    expect(result.current).toBe(pinned);

    act(() => {
      window.dispatchEvent(new StorageEvent("storage", {
        key: KEY,
        newValue: JSON.stringify({ version: 1, quick: ["charts.pin"], keys: { run: "F8" } }),
      }));
    });
    expect(result.current).toEqual({ version: 1, quick: ["charts.pin"], keys: { run: "F8" } });
    expect(prefs.keysOf("run")).toEqual(["F8"]);

    act(() => {
      window.dispatchEvent(new StorageEvent("storage", { key: null, newValue: null }));
    });
    expect(result.current).toEqual({ version: 1, quick: [], keys: {} });
  });
});
