import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { WORKSPACE_KEY } from "@/state/workspace";
import { PARTS } from "./parts";
import type { ReportDesign, SectionKey } from "./template";

const EXPECTED_ORDER: SectionKey[] = [...PARTS.slice(0, -1), "charts", "issues"];

const load = async () => {
  vi.resetModules();
  return import("./template");
};

const enabledKeys = (design: ReportDesign) => design.sections.filter((s) => s.on).map((s) => s.key);

describe("report templates", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
    window.localStorage.clear();
  });

  it("defines start sets and returns fresh copies", async () => {
    const { STARTS } = await load();
    expect(STARTS.full.sections.map((s) => s.key)).toEqual(EXPECTED_ORDER);
    expect(enabledKeys(STARTS.full)).toEqual(EXPECTED_ORDER);
    expect(enabledKeys(STARTS.summary)).toEqual(["flowsheet", "streams", "balance", "issues"]);
    expect(enabledKeys(STARTS.sheets)).toEqual(["sheets", "issues"]);
    expect(STARTS.sheets.units).toBe("selected");
    expect(STARTS.sheets.streams).toBe("all");
    expect(STARTS.own).toEqual(STARTS.full);

    const copy = STARTS.full;
    copy.author = "Changed";
    copy.page = "landscape";
    copy.sections[0].on = false;
    copy.sections.reverse();
    expect(STARTS.full.author).toBe("");
    expect(STARTS.full.page).toBe("portrait");
    expect(STARTS.full.sections[0]).toEqual({ key: "components", on: true });
    expect(STARTS.full.sections.map((s) => s.key)).toEqual(EXPECTED_ORDER);
  });

  it("cleans wrong types, control characters, duplicates and prototype keys", async () => {
    const { STARTS, cleanDesign } = await load();
    expect(cleanDesign(null)).toEqual(STARTS.full);
    expect(cleanDesign([])).toEqual(STARTS.full);
    expect(cleanDesign({ page: "wide", margin: "huge", streams: "some", units: 1, author: 2, project: false, sections: "bad" }))
      .toEqual(STARTS.full);

    const cleaned = cleanDesign({
      page: "landscape",
      margin: "narrow",
      streams: "selected",
      units: "selected",
      author: "A\u0000B\nC\rD\tE\u001fF\u007fG\u0080H\u009fI",
      project: `${"p".repeat(120)}overflow`,
      sections: [
        { key: "constructor", on: true },
        { key: "__proto__", on: true },
        { key: "toString", on: true },
        { key: "hasOwnProperty", on: true },
        { key: "unknown", on: true },
        { key: "streams", on: "yes" },
        { key: "streams", on: true },
        { key: "flowsheet", on: true },
        { key: "issues", on: false },
      ],
    });
    expect(cleaned.page).toBe("landscape");
    expect(cleaned.margin).toBe("narrow");
    expect(cleaned.streams).toBe("selected");
    expect(cleaned.units).toBe("selected");
    expect(cleaned.author).toBe("ABCDEFGHI");
    expect(cleaned.project).toBe("p".repeat(120));
    expect(cleaned.sections).toHaveLength(EXPECTED_ORDER.length);
    expect(new Set(cleaned.sections.map((s) => s.key))).toEqual(new Set(EXPECTED_ORDER));
    expect(cleaned.sections.find((s) => s.key === "streams")).toEqual({ key: "streams", on: false });
    expect(cleaned.sections.find((s) => s.key === "flowsheet")).toEqual({ key: "flowsheet", on: true });
    expect(cleaned.sections.find((s) => s.key === "issues")).toEqual({ key: "issues", on: true });

    const strippedThenCut = cleanDesign({ author: "a\n".repeat(70) });
    expect(strippedThenCut.author).toBe("a".repeat(70));
  });

  it("inserts missing charts switched off before issues for an older stored design", async () => {
    const oldDesign = {
      sections: PARTS.map((key) => ({ key, on: key === "flowsheet" || key === "streams" || key === "issues" })),
      page: "portrait",
      margin: "normal",
      author: "Alice",
      project: "Old",
      streams: "all",
      units: "all",
    };
    window.localStorage.setItem(
      "opd.report_templates",
      JSON.stringify({ version: 1, current: oldDesign, templates: [{ id: "old-1", name: "Older", design: oldDesign }] }),
    );
    const mod = await load();
    const { result } = renderHook(() => mod.useReportDesign());
    const keys = result.current.current.sections.map((s) => s.key);
    expect(keys).toEqual(EXPECTED_ORDER);
    expect(keys.indexOf("charts")).toBe(keys.indexOf("issues") - 1);
    expect(result.current.current.sections.find((s) => s.key === "charts")).toEqual({ key: "charts", on: false });
    expect(enabledKeys(result.current.current)).toEqual(["flowsheet", "streams", "issues"]);
    expect(result.current.templates[0].design.sections.find((s) => s.key === "charts")).toEqual({ key: "charts", on: false });
  });

  it("moves sections including issues and never toggles issues off", async () => {
    const { STARTS, moveSection, toggleSection } = await load();
    const full = STARTS.full;
    expect(moveSection(full, "components", -1)).toBe(full);
    expect(moveSection(full, "issues", 1)).toBe(full);
    expect(toggleSection(full, "issues")).toBe(full);

    const moved = moveSection(full, "issues", -1);
    expect(moved).not.toBe(full);
    expect(full.sections.at(-1)?.key).toBe("issues");
    expect(moved.sections.at(-2)?.key).toBe("issues");
    expect(moved.sections.at(-1)?.key).toBe("charts");

    const toggled = toggleSection(full, "charts");
    expect(toggled).not.toBe(full);
    expect(full.sections.find((s) => s.key === "charts")?.on).toBe(true);
    expect(toggled.sections.find((s) => s.key === "charts")?.on).toBe(false);
  });

  it("reports switched-on sections that are not available", async () => {
    const { STARTS, missingSections } = await load();
    const available: SectionKey[] = ["components", "flowsheet", "streams", "units", "issues"];
    expect(missingSections(STARTS.summary, available)).toEqual(["balance"]);
    expect(missingSections(STARTS.sheets, available)).toEqual(["sheets"]);
    expect(missingSections(STARTS.summary, ["flowsheet", "streams", "balance", "issues"])).toEqual([]);
  });

  it("starts current from full minus old workspace hiddenParts when nothing is stored", async () => {
    window.localStorage.setItem(WORKSPACE_KEY, JSON.stringify({ hiddenParts: ["pid", "advice", "issues", "constructor"] }));
    const mod = await load();
    const { result } = renderHook(() => mod.useReportDesign());
    const expectedOn = EXPECTED_ORDER.filter((k) => k !== "pid" && k !== "advice");
    expect(enabledKeys(result.current.current)).toEqual(expectedOn);
    expect(result.current.templates).toEqual([]);
  });

  it("saves, renames and deletes templates with name rules and a 12-template limit", async () => {
    const mod = await load();
    const live = () => renderHook(() => mod.useReportDesign()).result.current;

    expect(mod.saveTemplate("", mod.STARTS.summary)).toBe("invalid_name");
    expect(mod.saveTemplate("   \t\n  ", mod.STARTS.summary)).toBe("invalid_name");
    expect(mod.saveTemplate("x".repeat(61), mod.STARTS.summary)).toBe("invalid_name");

    expect(mod.saveTemplate("  First  ", { ...mod.STARTS.summary, author: "Alice", project: "Private" })).toBeUndefined();
    expect(mod.saveTemplate("first", mod.STARTS.sheets)).toBe("exists");
    expect(live().templates[0].name).toBe("First");
    expect(live().templates[0].design).toEqual(mod.STARTS.summary);

    for (let i = 2; i <= 11; i++) {
      expect(mod.saveTemplate(`Template ${i}`, mod.STARTS.full)).toBeUndefined();
    }
    expect(mod.saveTemplate("x".repeat(60), mod.STARTS.full)).toBeUndefined();
    expect(live().templates).toHaveLength(12);
    expect(mod.saveTemplate("Template 13", mod.STARTS.full)).toBe("limit_reached");
    expect(live().templates).toHaveLength(12);

    const [first, second] = live().templates;
    expect(mod.renameTemplate(first.id, "")).toBe("invalid_name");
    expect(mod.renameTemplate(first.id, "y".repeat(61))).toBe("invalid_name");
    expect(mod.renameTemplate(first.id, second.name.toUpperCase())).toBe("exists");
    expect(mod.renameTemplate(first.id, "  first  ")).toBeUndefined();
    expect(live().templates[0].name).toBe("first");

    act(() => mod.deleteTemplate(second.id));
    expect(live().templates).toHaveLength(11);
    expect(mod.saveTemplate("Template 13", mod.STARTS.sheets)).toBeUndefined();
    expect(live().templates).toHaveLength(12);

    const stored = JSON.parse(window.localStorage.getItem(mod.TEMPLATES_KEY) ?? "{}") as { templates: unknown[] };
    expect(stored.templates).toHaveLength(12);

    const extra = Array.from({ length: 13 }, (_, i) => ({ id: `id-${i}`, name: `T${i}`, design: mod.STARTS.summary }));
    window.localStorage.setItem(mod.TEMPLATES_KEY, JSON.stringify({ version: 1, current: mod.STARTS.summary, templates: extra }));
    const reloaded = await load();
    expect(renderHook(() => reloaded.useReportDesign()).result.current.templates).toHaveLength(12);
  });

  it("keeps a stable snapshot and follows storage events from other tabs", async () => {
    const mod = await load();
    const { result, rerender } = renderHook(() => mod.useReportDesign());
    const initial = result.current;
    rerender();
    expect(result.current).toBe(initial);

    act(() => {
      window.dispatchEvent(new StorageEvent("storage", { key: "other.key" }));
    });
    expect(result.current).toBe(initial);

    const updated = {
      version: 1,
      current: { ...mod.STARTS.sheets, author: "Tab 2" },
      templates: [{ id: "tab2", name: "From tab", design: mod.STARTS.summary }],
    };
    window.localStorage.setItem(mod.TEMPLATES_KEY, JSON.stringify(updated));
    act(() => {
      window.dispatchEvent(new StorageEvent("storage", { key: mod.TEMPLATES_KEY }));
    });
    expect(result.current).not.toBe(initial);
    expect(result.current.current.author).toBe("Tab 2");
    expect(result.current.current.units).toBe("selected");
    expect(result.current.templates.map((t) => t.name)).toEqual(["From tab"]);

    const afterEvent = result.current;
    act(() => mod.setCurrent(mod.STARTS.summary));
    expect(result.current).not.toBe(afterEvent);
    expect(enabledKeys(result.current.current)).toEqual(["flowsheet", "streams", "balance", "issues"]);
  });

  it("never throws when localStorage throws on getItem and setItem", async () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked read");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked write");
    });

    const mod = await load();
    const { result } = renderHook(() => mod.useReportDesign());
    expect(result.current.current).toEqual(mod.STARTS.full);

    act(() => {
      mod.setCurrent({ ...mod.STARTS.sheets, author: "Memory" });
      expect(mod.saveTemplate("Local", mod.STARTS.summary)).toBe("storage");
    });
    expect(result.current.current.author).toBe("Memory");
    expect(result.current.templates).toEqual([]);

    act(() => {
      window.dispatchEvent(new StorageEvent("storage", { key: mod.TEMPLATES_KEY }));
    });
    expect(result.current.current.author).toBe("Memory");
  });
});
