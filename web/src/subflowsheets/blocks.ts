import { useSyncExternalStore } from "react";
import { emptyFlowsheet, makeId, type Component, type Flowsheet } from "@/opd/types";
import { copyUnits, pasteUnits, type Clip } from "@/state/clipboard";
import { defaultPosition } from "@/state/flowsheet";
import { parseDocument } from "@/state/persistence";
import { editSub, makeSub, subOf, subsOf } from "./model";

/**
 * Process blocks that can be used again (T276, D250). A saved block is a small flowsheet of its own with one
 * subflowsheet, so it has the same checks as a process and its file opens as one too.
 */
export interface SavedBlock { id: string; name: string; doc: Flowsheet }
export const BLOCKS_KEY = "opd.blocks.v1";
/** What the palette carries for a saved block, in the place of a unit type. */
export const BLOCK_TYPE = "block:";

/** Whether `id` is named in units or streams: in a composition, a reaction, a key component. */
const names = (value: unknown, id: string): boolean => Array.isArray(value) ? value.some((v) => names(v, id))
  : value && typeof value === "object" ? Object.entries(value).some(([k, v]) => k === id || names(v, id)) : value === id;

function rename<T>(value: T, ids: Map<string, string>): T {
  if (Array.isArray(value)) return value.map((v) => rename(v, ids)) as T;
  if (value && typeof value === "object") return Object.fromEntries(Object.entries(value).map(([k, v]) => [ids.get(k) ?? k, rename(v, ids)])) as T;
  return (typeof value === "string" ? ids.get(value) ?? value : value) as T;
}

/** A subflowsheet as a document of its own, with the components it uses. */
export function blockOf(doc: Flowsheet, id: string): Flowsheet | null {
  const sub = subOf(doc, id), clip = copyUnits(doc, [], [id]);
  if (!sub || !clip) return null;
  const used = [clip.units.map((u) => [u.specs, u.options]), clip.streams.map((s) => s.state)];
  return { ...emptyFlowsheet(sub.name), thermo: { package: doc.thermo.package }, components: structuredClone(doc.components.filter((c) => names(used, c.id))),
    units: clip.units, streams: clip.streams, layout: clip.layout, subflowsheets: clip.subflowsheets };
}

/** Any process as a block: one without a single block of its own is put into one. */
export function asBlock(doc: Flowsheet): Flowsheet | null {
  const held = new Set(subsOf(doc).flatMap((s) => s.units));
  const loose = doc.units.filter((u) => !held.has(u.id)).map((u) => u.id), tops = subsOf(doc).filter((s) => !s.parent).map((s) => s.id);
  if (!loose.length && tops.length === 1) return blockOf(doc, tops[0]);
  const made = makeSub(doc, null, loose, tops, doc.name.slice(0, 80), (id) => doc.layout?.[id] ?? defaultPosition(doc.units.findIndex((u) => u.id === id)));
  return made && blockOf(made.doc, made.id);
}

/** The document with the block added at `at` on `sheet`. Components are matched by CAS number, and those missing are added. */
export function insertBlock(doc: Flowsheet, block: Flowsheet, at: { x: number; y: number }, sheet: string | null): { doc: Flowsheet; id: string } | null {
  const components: Component[] = [...doc.components];
  const ids = new Map<string, string>();
  for (const c of block.components) {
    const known = components.find((d) => (c.cas && d.cas ? d.cas === c.cas : d.id === c.id && d.name === c.name));
    const id = known?.id ?? makeId(c.id, components.map((d) => d.id));
    if (!known) components.push({ ...c, id });
    if (id !== c.id) ids.set(c.id, id);
  }
  const inner = (u: Flowsheet["units"][number]) => ({ ...u, ...(u.specs ? { specs: rename(u.specs, ids) } : {}), ...(u.options ? { options: rename(u.options, ids) } : {}) });
  const clip: Clip = { layout: block.layout ?? {}, subflowsheets: block.subflowsheets, units: block.units.map(inner),
    streams: block.streams.map((s) => (s.state ? { ...s, state: rename(s.state, ids) } : s)) };
  const { doc: next, subs } = pasteUnits({ ...doc, components }, clip, 0, sheet);
  return subs.length === 1 ? { doc: editSub(next, subs[0], { at }), id: subs[0] } : null;
}

// ---- the user's blocks, kept in this browser ----

let raw: string | null | undefined;
let list: SavedBlock[] = [];
const listeners = new Set<() => void>();

export function blocks(): SavedBlock[] {
  let text: string | null = null;
  try { text = window.localStorage.getItem(BLOCKS_KEY); } catch { /* Storage may be blocked. */ }
  if (text !== raw) {
    raw = text;
    try {
      const data = JSON.parse(text ?? "[]") as SavedBlock[];
      list = Array.isArray(data) ? data.filter((b) => b && typeof b.id === "string" && typeof b.name === "string" && parseDocument(JSON.stringify(b.doc ?? null)).ok) : [];
    } catch { list = []; }
  }
  return list;
}

function write(next: SavedBlock[]): boolean {
  try { window.localStorage.setItem(BLOCKS_KEY, JSON.stringify(next)); } catch { return false; }
  listeners.forEach((f) => f());
  return true;
}

/** Keeps the block; one of the same name is replaced. False when the browser has no room for it. */
export const saveBlock = (doc: Flowsheet): boolean => {
  const old = blocks().find((b) => b.name === doc.name);
  const block = { id: old?.id ?? `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`, name: doc.name, doc };
  return write(old ? blocks().map((b) => (b === old ? block : b)) : [...blocks(), block]);
};
export const deleteBlock = (id: string) => write(blocks().filter((b) => b.id !== id));

export const useBlocks = (): SavedBlock[] => useSyncExternalStore((f) => {
  listeners.add(f);
  window.addEventListener("storage", f);
  return () => { listeners.delete(f); window.removeEventListener("storage", f); };
}, blocks);
