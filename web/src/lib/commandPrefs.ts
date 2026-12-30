import { useSyncExternalStore } from "react";
import { commandId, commands, type Command } from "./commands";
import type { CommandId } from "./commandSearch";
import { readShortcutKeys } from "./shortcuts";

export const PREFS_KEY = "opd.commands";
export const FIXED_QUICK = ["save", "undo", "redo"] as const satisfies readonly CommandId[];
export const MAX_QUICK = 8;

export interface CommandPrefs {
  version: 1;
  quick: CommandId[];
  keys: Partial<Record<CommandId, string>>;
}
export type PinRefusal = "full" | "fixed" | "already";
export type KeyRefusal = { reason: "invalid" | "reserved" | "conflict"; with?: CommandId };
type CommandInfo = Pick<Command<never, never>, "name" | "targetKind" | "keys">;
type ParsedKey = { ctrl: boolean; shift: boolean; alt: boolean; key: string };

const DEFAULT_PREFS: CommandPrefs = { version: 1, quick: [], keys: {} };
const FIXED_SET = new Set<string>(FIXED_QUICK);
const ALLOWED_KEY = /^[A-Za-z0-9]$/;
const ALLOWED_FN = /^F([2-4]|8|9|10)$/i;
const hasOwn = Object.prototype.hasOwnProperty;
const RESERVED = new Set<string>([
  ..."ABCDEFGHIJKLMNOPQRSTUVWX0123456789".split("").map((k) => `ctrl+${k.toLowerCase()}`),
  ..."NTWRIJCBPOQ".split("").map((k) => `ctrl+shift+${k.toLowerCase()}`),
  "ctrl+shift+delete",
  "f3", "f4", "f10", "shift+f10", "ctrl+f4",
]);

// Map keeps lookup off Object.prototype for stored ids such as "constructor".
const COMMAND_MAP = new Map<string, CommandInfo>();
for (const [key, value] of Object.entries(commands)) {
  if (key !== "charts" && "keys" in value) COMMAND_MAP.set(key, value);
}
for (const [key, value] of Object.entries(commands.charts)) COMMAND_MAP.set(`charts.${key}`, value);
export const commandEntries = [...COMMAND_MAP];

export const findCommand = (id: string): CommandInfo | undefined => COMMAND_MAP.get(id);
export const isCommandId = (id: string): id is CommandId => COMMAND_MAP.has(id);
const defaultKeysOf = (id: string): readonly string[] => COMMAND_MAP.get(id)?.keys ?? [];
const isRecord = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);
const isDefaultOf = (id: string, combo: string) => defaultKeysOf(id).some((k) => k.toLowerCase() === combo.toLowerCase());
const isAllowed = (p: ParsedKey) => !p.alt && (ALLOWED_FN.test(p.key) || (p.ctrl && ALLOWED_KEY.test(p.key)));
const ownKey = (id: CommandId) => (hasOwn.call(current.keys, id) ? current.keys[id] : undefined);

function parseCombination(raw: string): ParsedKey | null {
  const parts = raw.split("+").map((p) => p.trim());
  if (!parts.length || parts.some((p) => !p)) return null;
  let ctrl = false, shift = false, alt = false;
  for (const mod of parts.slice(0, -1)) {
    const m = mod.toLowerCase();
    if (m === "ctrl" || m === "meta") { if (ctrl) return null; ctrl = true; }
    else if (m === "shift") { if (shift) return null; shift = true; }
    else if (m === "alt") { if (alt) return null; alt = true; }
    else return null;
  }
  return { ctrl, shift, alt, key: parts[parts.length - 1] };
}

function formatKey({ ctrl, shift, key }: ParsedKey): string {
  const prefix = (ctrl ? "Ctrl+" : "") + (shift ? "Shift+" : "");
  const name = key.length === 1 || ALLOWED_FN.test(key) ? key.toUpperCase() : key[0].toUpperCase() + key.slice(1).toLowerCase();
  return prefix + name;
}

export function combinationOf(event: Pick<KeyboardEvent, "key" | "ctrlKey" | "metaKey" | "shiftKey" | "altKey">): string | null {
  const parsed: ParsedKey = { ctrl: event.ctrlKey || event.metaKey, shift: event.shiftKey, alt: event.altKey, key: event.key };
  return isAllowed(parsed) ? formatKey(parsed) : null;
}

function checkCombination(id: string, raw: string): { value: string } | { reason: "invalid" | "reserved" } {
  const parsed = parseCombination(raw);
  if (!parsed) return { reason: "invalid" };
  const value = formatKey(parsed);
  if (!parsed.alt && RESERVED.has(value.toLowerCase()) && !isDefaultOf(id, value)) return { reason: "reserved" };
  return isAllowed(parsed) || isDefaultOf(id, value) ? { value } : { reason: "invalid" };
}

function parseRaw(raw: string | null): CommandPrefs {
  if (!raw) return DEFAULT_PREFS;
  let parsed: unknown;
  try { parsed = JSON.parse(raw); } catch { return DEFAULT_PREFS; }
  if (!isRecord(parsed) || parsed.version !== 1) return DEFAULT_PREFS;
  const quick: CommandId[] = [];
  const seen = new Set<string>();
  if (Array.isArray(parsed.quick)) {
    for (const item of parsed.quick) {
      if (quick.length >= MAX_QUICK) break;
      if (typeof item !== "string" || !isCommandId(item) || FIXED_SET.has(item) || seen.has(item)) continue;
      seen.add(item);
      quick.push(item);
    }
  }
  const candidate = new Map<string, string>();
  const used = new Set<string>();
  if (isRecord(parsed.keys)) {
    for (const [id, val] of Object.entries(parsed.keys)) {
      if (!isCommandId(id) || typeof val !== "string") continue;
      const res = checkCombination(id, val);
      if ("reason" in res || defaultKeysOf(id)[0]?.toLowerCase() === res.value.toLowerCase()) continue;
      const lower = res.value.toLowerCase();
      if (!used.has(lower)) { used.add(lower); candidate.set(id, res.value); }
    }
  }
  // Repeat until stable so dropping one entry restores its default for conflict checks.
  for (let changed = true; changed;) {
    changed = false;
    for (const [id, value] of candidate) {
      const lower = value.toLowerCase();
      const clash = commandEntries.some(([other, cmd]) => other !== id &&
        (candidate.has(other) ? cmd.keys.slice(1) : cmd.keys).some((k) => k.toLowerCase() === lower));
      if (clash) { candidate.delete(id); changed = true; }
    }
  }
  const keys: Partial<Record<CommandId, string>> = {};
  for (const [id, value] of candidate) keys[id as CommandId] = value;
  return { version: 1, quick, keys };
}

let current: CommandPrefs = (() => {
  try { return parseRaw(window.localStorage.getItem(PREFS_KEY)); } catch { return DEFAULT_PREFS; }
})();
const listeners = new Set<() => void>();
const emit = () => listeners.forEach((l) => l());
const save = (next: CommandPrefs) => {
  current = next;
  try { window.localStorage.setItem(PREFS_KEY, JSON.stringify(next)); } catch { /* lasts until page close */ }
  emit();
};
function onStorage(event: StorageEvent) {
  if (event.key !== null && event.key !== PREFS_KEY) return;
  try { if (event.storageArea && event.storageArea !== window.localStorage) return; } catch { return; }
  current = event.key === null ? DEFAULT_PREFS : parseRaw(event.newValue);
  emit();
}
if (typeof window !== "undefined") window.addEventListener("storage", onStorage);

export const getPrefs = () => current;
const subscribe = (l: () => void) => { listeners.add(l); return () => { listeners.delete(l); }; };
export const usePrefs = (): CommandPrefs => useSyncExternalStore(subscribe, getPrefs, () => DEFAULT_PREFS);

export function pin(id: CommandId): PinRefusal | undefined {
  if (!isCommandId(id)) return undefined;
  if (FIXED_SET.has(id)) return "fixed";
  if (current.quick.includes(id)) return "already";
  if (current.quick.length >= MAX_QUICK) return "full";
  save({ ...current, quick: [...current.quick, id] });
}
export const unpin = (id: CommandId) => { if (current.quick.includes(id)) save({ ...current, quick: current.quick.filter((x) => x !== id) }); };
export function move(id: CommandId, delta: -1 | 1) {
  const i = current.quick.indexOf(id), j = i + delta;
  if (i < 0 || j < 0 || j >= current.quick.length) return;
  const quick = [...current.quick];
  [quick[i], quick[j]] = [quick[j], quick[i]];
  save({ ...current, quick });
}
export const resetQuick = () => { if (current.quick.length) save({ ...current, quick: [] }); };

export function keysOf(id: CommandId): string[] {
  if (!isCommandId(id)) return [];
  const own = ownKey(id);
  const taken = new Set<string>();
  for (const [k, v] of Object.entries(current.keys)) if (k !== id && v) taken.add(v.toLowerCase());
  const rest = (own ? defaultKeysOf(id).slice(1) : defaultKeysOf(id))
    .filter((k) => !taken.has(k.toLowerCase()) && (!own || k.toLowerCase() !== own.toLowerCase()));
  return own ? [own, ...rest] : rest;
}
export function setKey(id: CommandId, combination: string): KeyRefusal | undefined {
  if (!isCommandId(id)) return { reason: "invalid" };
  const res = checkCombination(id, combination);
  if ("reason" in res) return res;
  const lower = res.value.toLowerCase();
  for (const [other] of commandEntries) {
    if (other !== id && keysOf(other as CommandId).some((k) => k.toLowerCase() === lower)) return { reason: "conflict", with: other as CommandId };
  }
  const isFirstDefault = defaultKeysOf(id)[0]?.toLowerCase() === lower;
  if (ownKey(id) === (isFirstDefault ? undefined : res.value)) return undefined;
  const keys = { ...current.keys };
  if (isFirstDefault) delete keys[id]; else keys[id] = res.value;
  save({ ...current, keys });
}
export function clearKey(id: CommandId) {
  if (!hasOwn.call(current.keys, id)) return;
  const keys = { ...current.keys };
  delete keys[id];
  save({ ...current, keys });
}
export const resetKeys = () => { if (Object.keys(current.keys).length) save({ ...current, keys: {} }); };

readShortcutKeys(binding => {
  const id = commandId(binding);
  return id && isCommandId(id) ? keysOf(id) : binding.keys;
});
