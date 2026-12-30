import { useSyncExternalStore } from "react";
import { getWorkspace } from "@/state/workspace";
import { PARTS, type PartKey } from "./parts";

export type SectionKey = PartKey | "charts";

export interface ReportDesign {
  sections: { key: SectionKey; on: boolean }[];
  page: "portrait" | "landscape";
  margin: "normal" | "narrow";
  author: string;
  project: string;
  streams: "all" | "selected";
  units: "all" | "selected";
}

export interface SavedTemplate {
  id: string;
  name: string;
  design: ReportDesign;
}

export interface TemplateStore {
  version: 1;
  current: ReportDesign;
  templates: SavedTemplate[];
}

export type TemplateError = "limit_reached" | "invalid_name" | "exists" | "storage";
export type StartKey = "summary" | "full" | "sheets" | "own";
type SectionEntry = { key: SectionKey; on: boolean };

export const TEMPLATES_KEY = "opd.report_templates";
export const TEMPLATE_LIMIT = 12;
const NAME_LIMIT = 60;
const TEXT_LIMIT = 120;

const issuesIndex = PARTS.indexOf("issues");
const ORDER: readonly SectionKey[] = [...PARTS.slice(0, issuesIndex), "charts", ...PARTS.slice(issuesIndex)];
// Set lookups ignore prototype keys such as "constructor" or "__proto__".
const SECTION_SET = new Set<string>(ORDER);

function makeStart(on: readonly SectionKey[], patch?: Partial<Omit<ReportDesign, "sections">>): ReportDesign {
  const enabled = new Set<string>(on);
  return {
    sections: ORDER.map((key) => ({ key, on: key === "issues" || enabled.has(key) })),
    page: "portrait",
    margin: "normal",
    author: "",
    project: "",
    streams: "all",
    units: "all",
    ...patch,
  };
}

export const STARTS: Record<StartKey, ReportDesign> = Object.freeze({
  get summary() {
    return makeStart(["flowsheet", "streams", "balance", "issues"]);
  },
  get full() {
    return makeStart(ORDER);
  },
  get sheets() {
    return makeStart(["sheets", "issues"], { units: "selected" });
  },
  get own() {
    return makeStart(ORDER);
  },
});

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

const cleanText = (value: unknown): string =>
  typeof value === "string" ? value.replace(/[\u0000-\u001f\u007f-\u009f]/g, "").slice(0, TEXT_LIMIT) : "";

function cleanName(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const trimmed = value.trim();
  return trimmed.length >= 1 && trimmed.length <= NAME_LIMIT ? trimmed : null;
}

function cleanSections(list: unknown[]): SectionEntry[] {
  const seen = new Set<SectionKey>();
  const result: SectionEntry[] = [];
  for (const item of list) {
    if (!isRecord(item) || typeof item.key !== "string" || !SECTION_SET.has(item.key)) continue;
    const key = item.key as SectionKey;
    if (seen.has(key)) continue;
    seen.add(key);
    result.push({ key, on: key === "issues" || item.on === true });
  }
  for (let i = 0; i < ORDER.length; i++) {
    const key = ORDER[i];
    if (seen.has(key)) continue;
    const prev = i > 0 ? result.findIndex((s) => s.key === ORDER[i - 1]) : -1;
    result.splice(prev >= 0 ? prev + 1 : 0, 0, { key, on: key === "issues" });
  }
  return result;
}

export function cleanDesign(value: unknown): ReportDesign {
  const base = STARTS.full;
  if (!isRecord(value)) return base;
  return {
    sections: Array.isArray(value.sections) ? cleanSections(value.sections) : base.sections,
    page: value.page === "landscape" ? "landscape" : base.page,
    margin: value.margin === "narrow" ? "narrow" : base.margin,
    author: cleanText(value.author),
    project: cleanText(value.project),
    streams: value.streams === "selected" ? "selected" : base.streams,
    units: value.units === "selected" ? "selected" : base.units,
  };
}

export function moveSection(design: ReportDesign, key: SectionKey, delta: -1 | 1): ReportDesign {
  const index = design.sections.findIndex((s) => s.key === key);
  const target = index + delta;
  if (index < 0 || target < 0 || target >= design.sections.length) return design;
  const sections = design.sections.slice();
  const [moved] = sections.splice(index, 1);
  sections.splice(target, 0, moved);
  return { ...design, sections };
}

export function toggleSection(design: ReportDesign, key: SectionKey): ReportDesign {
  if (key === "issues") return design;
  const index = design.sections.findIndex((s) => s.key === key);
  if (index < 0) return design;
  return {
    ...design,
    sections: design.sections.map((s, i) => (i === index ? { ...s, on: !s.on } : s)),
  };
}

export function missingSections(design: ReportDesign, available: readonly SectionKey[]): SectionKey[] {
  const has = new Set<string>(available);
  return design.sections.filter((s) => s.on && !has.has(s.key)).map((s) => s.key);
}

function startFromWorkspace(): ReportDesign {
  const hidden = new Set<string>(getWorkspace().hiddenParts);
  const full = STARTS.full;
  return {
    ...full,
    sections: full.sections.map((s) => ({
      key: s.key,
      on: s.key === "issues" || !hidden.has(s.key),
    })),
  };
}

const initialStore = (): TemplateStore => ({ version: 1, current: startFromWorkspace(), templates: [] });

function cleanTemplates(value: unknown): SavedTemplate[] {
  if (!Array.isArray(value)) return [];
  const ids = new Set<string>();
  const names = new Set<string>();
  const result: SavedTemplate[] = [];
  for (const item of value) {
    if (result.length >= TEMPLATE_LIMIT) break;
    if (!isRecord(item) || typeof item.id !== "string" || !item.id || ids.has(item.id)) continue;
    const name = cleanName(item.name);
    if (!name) continue;
    const lower = name.toLowerCase();
    if (names.has(lower)) continue;
    ids.add(item.id);
    names.add(lower);
    result.push({ id: item.id, name, design: templateDesign(item.design) });
  }
  return result;
}

function parseStore(raw: string | null): TemplateStore {
  if (raw === null) return initialStore();
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!isRecord(parsed) || parsed.version !== 1) return initialStore();
    return {
      version: 1,
      current: cleanDesign(parsed.current),
      templates: cleanTemplates(parsed.templates),
    };
  } catch {
    return initialStore();
  }
}

function loadStore(): TemplateStore {
  try {
    return parseStore(window.localStorage.getItem(TEMPLATES_KEY));
  } catch {
    return initialStore();
  }
}

let store = loadStore();
const listeners = new Set<() => void>();

const notify = () => listeners.forEach((l) => l());

function commit(next: TemplateStore, requireStorage = false): TemplateError | undefined {
  try {
    window.localStorage.setItem(TEMPLATES_KEY, JSON.stringify(next));
  } catch {
    if (requireStorage) return "storage";
  }
  store = next;
  notify();
}

function templateDesign(design: unknown): ReportDesign {
  return { ...cleanDesign(design), author: "", project: "" };
}

function onStorage(event: StorageEvent) {
  if (event.key !== null && event.key !== TEMPLATES_KEY) return;
  let raw: string | null;
  try {
    raw = window.localStorage.getItem(TEMPLATES_KEY);
  } catch {
    return;
  }
  store = parseStore(raw);
  notify();
}

// Always listening: a stale copy would overwrite the templates another tab saved.
if (typeof window !== "undefined") window.addEventListener("storage", onStorage);

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

const getSnapshot = () => store;

function nextId(): string {
  let id =
    typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
      ? crypto.randomUUID()
      : `tpl-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  while (store.templates.some((t) => t.id === id)) {
    id = `tpl-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  }
  return id;
}

export function saveTemplate(name: string, design: ReportDesign): TemplateError | undefined {
  const trimmed = cleanName(name);
  if (!trimmed) return "invalid_name";
  if (store.templates.length >= TEMPLATE_LIMIT) return "limit_reached";
  const lower = trimmed.toLowerCase();
  if (store.templates.some((t) => t.name.toLowerCase() === lower)) return "exists";
  return commit({ ...store, templates: [...store.templates, { id: nextId(), name: trimmed, design: templateDesign(design) }] }, true);
}

export function renameTemplate(id: string, name: string): TemplateError | undefined {
  const index = store.templates.findIndex((t) => t.id === id);
  if (index < 0) return undefined;
  const trimmed = cleanName(name);
  if (!trimmed) return "invalid_name";
  const lower = trimmed.toLowerCase();
  if (store.templates.some((t) => t.id !== id && t.name.toLowerCase() === lower)) return "exists";
  if (store.templates[index].name === trimmed) return undefined;
  const templates = store.templates.slice();
  templates[index] = { ...templates[index], name: trimmed };
  return commit({ ...store, templates }, true);
}

export function deleteTemplate(id: string): TemplateError | undefined {
  const templates = store.templates.filter((t) => t.id !== id);
  if (templates.length === store.templates.length) return;
  return commit({ ...store, templates }, true);
}

export function setCurrent(design: ReportDesign): void {
  commit({ ...store, current: cleanDesign(design) });
}

export function useReportDesign(): TemplateStore {
  return useSyncExternalStore(subscribe, getSnapshot);
}
