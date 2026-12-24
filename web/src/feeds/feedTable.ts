import { componentByCas } from "@/components-db/search";
import { massFractions, meanMolarMass, moleFractions } from "@/opd/mass";
import type { Component, StreamState } from "@/opd/types";
import type { Cell } from "./sheets";
import { FEED_UNITS, toSI, unitOf } from "./units";

export type Field = "temperature" | "pressure" | "flow" | "vapor_fraction" | "composition";
/** How the composition columns are meant: shares, or the flow of each component. */
export type Basis = "mole" | "mass" | "flow";

export interface FeedColumn {
  header: string;
  field: Field;
  component?: string;
  /** Unit written in the table; null if there is none. */
  unit: string | null;
  values: Cell[];
}

export interface FeedTable {
  streams: string[];
  columns: FeedColumn[];
  /** Headers that are neither a condition of a feed nor a component of this flowsheet. */
  unused: string[];
  basis: Basis;
  decimal: "." | ",";
}

const fold = (s: string) => s.toLowerCase().replace(/ı|i̇/g, "i").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").replace(/[_\s]+/g, " ").trim();

const LABELS: Record<Field | "stream", string[]> = {
  stream: ["stream", "stream name", "stream no", "stream no.", "stream id", "name", "feed", "feed name", "akim", "akim adi", "akim no", "ad", "besleme", "besleme adi"],
  temperature: ["temperature", "temp", "temp.", "t", "sicaklik"],
  pressure: ["pressure", "press", "press.", "p", "basinc"],
  flow: ["flow", "flow rate", "flowrate", "f", "molar flow", "mole flow", "mole flows", "molar flows", "molar flow rate", "mass flow", "mass flows", "mass flow rate", "total flow",
    "total molar flow", "total mass flow", "debi", "molar debi", "mol debisi", "kutlesel debi", "kutle debisi", "toplam debi", "toplam molar debi", "toplam kutlesel debi"],
  vapor_fraction: ["vapor fraction", "vapour fraction", "vapor frac", "vapor frac.", "molar vapor fraction", "vf", "buhar kesri", "buhar orani"],
  composition: [],
};
const FIELD_OF = new Map((Object.keys(LABELS) as (Field | "stream")[]).flatMap((f) => LABELS[f].map((l) => [l, f] as const)));
const SHARE = /^(?:(x|y|z|mole frac(?:tion)?|molar fraction|mol kesri|mol%?)|(w|mass frac(?:tion)?|weight frac(?:tion)?|kutle kesri|kutlesel kesir|wt%?))[\s:]+(?=\S)/;

/** "Temperature [°C]", "T (K)", "P, bar" and "Flow kmol/h" as a name and a unit. */
function split(header: string): { name: string; unit: string | null } {
  const bracket = /^(.*?)\s*[[(]\s*([^[\]]+?)\s*[\])]$/.exec(header);
  if (bracket && unitOf(bracket[2])) return { name: bracket[1], unit: unitOf(bracket[2]) };
  const tail = /^(.+?)\s*(?:[,;]|\s\/|\s)\s*(\S+)$/.exec(header);
  if (tail && unitOf(tail[2]) && !/^[\d-]+$/.test(tail[2])) return { name: tail[1], unit: unitOf(tail[2]) };
  return { name: header, unit: null };
}

function namesOf(components: Component[]): Map<string, string> {
  const names = new Map<string, string>();
  const formulas = new Map<string, string[]>();
  for (const c of components) {
    const entry = c.cas ? componentByCas(c.cas) : undefined;
    for (const n of [c.id, c.name, c.cas, entry?.name, ...(entry?.synonyms ?? [])]) if (n && !names.has(fold(n))) names.set(fold(n), c.id);
    const formula = c.formula ?? entry?.formula;
    if (formula) formulas.set(fold(formula), [...(formulas.get(fold(formula)) ?? []), c.id]);
  }
  // Isomers share a formula, so it names a component only when it is the only one.
  for (const [formula, ids] of formulas) if (ids.length === 1 && !names.has(formula)) names.set(formula, ids[0]);
  return names;
}

interface Meaning { field: Field | "stream"; component?: string; unit: string | null; mass: boolean; exact: boolean }

function meaningOf(header: Cell, components: Map<string, string>): Meaning | null {
  if (typeof header !== "string" || !header) return null;
  for (const { name, unit } of [{ name: header, unit: null }, split(header)]) {
    const label = fold(name);
    const share = SHARE.exec(label);
    const component = components.get(label) ?? (share ? components.get(label.slice(share[0].length)) : undefined);
    if (component) return { field: "composition", component, unit, mass: !!share?.[2] || /wt|mass|ağ|küt/i.test(header), exact: components.has(label) };
    const field = FIELD_OF.get(label);
    if (field) return { field, unit, mass: false, exact: true };
  }
  return null;
}

const turned = (rows: Cell[][]): Cell[][] => Array.from({ length: Math.max(0, ...rows.map((r) => r.length)) }, (_, k) => rows.map((r) => r[k] ?? ""));

/** Decimal mark of a table whose numbers are text. "1,234" can be both, so clear cases decide first. */
export function guessDecimal(cells: Cell[]): "." | "," {
  const texts = cells.filter((c): c is string => typeof c === "string" && /^[-+]?[\d.,]+(e[-+]?\d+)?%?$/i.test(c));
  const clear = (mark: string, other: string) => texts.some((s) => {
    const body = s.replace(/[-+%]|e.*$/gi, "");
    const parts = body.split(mark);
    return parts.length === 2 && !parts[1].includes(other) && (parts[1].length !== 3 || parts[0] === "0" || parts[0] === "" || parts[0].includes(other) || parts[0].length > 3);
  });
  return clear(",", ".") && !clear(".", ",") ? "," : ".";
}

/** A cell as a number: null when empty, NaN when it is no number. */
export function numberOf(cell: Cell, decimal: "." | ","): number | null {
  if (typeof cell === "number") return cell;
  const text = cell.replace(/[\s\u00a0'’]/g, "").replace(/−/g, "-");
  if (!text || /^[-–—]+$/.test(text)) return null;
  const percent = text.endsWith("%");
  const body = (percent ? text.slice(0, -1) : text).split(decimal === "," ? "." : ",").join("").replace(",", ".");
  const value = /^[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?$/i.test(body) ? Number(body) : NaN;
  return percent ? value / 100 : value;
}

/**
 * Finds the feeds in a sheet: one stream per row or one per column, with the header anywhere near the top.
 * Null when no condition of a feed is named.
 */
export function readFeedTable(rows: Cell[][], components: Component[]): FeedTable | null {
  const names = namesOf(components);
  let best: { rows: Cell[][]; at: number; score: number } | null = null;
  for (const table of [rows, turned(rows)]) {
    table.slice(0, 30).forEach((row, at) => {
      const found = row.map((c) => meaningOf(c, names)).filter((m) => m && m.field !== "stream");
      const score = new Set(found.map((m) => m!.component ?? m!.field)).size;
      if (score > (best?.score ?? 0)) best = { rows: table, at, score };
    });
  }
  if (!best) return null;
  const { rows: table, at } = best as { rows: Cell[][]; at: number };
  const header = table[at];
  let body = table.slice(at + 1).filter((r) => r.some((c) => c !== ""));
  // A line of units below the header, as in the results this app writes.
  const isUnits = (r: Cell[]) => {
    const cells = r.filter((c, k) => c !== "" && meaningOf(header[k], names) && meaningOf(header[k], names)!.field !== "stream");
    return cells.length > 0 && cells.every((c) => typeof c === "string" && unitOf(c) !== null && !/^\d/.test(c));
  };
  const units = body.length && isUnits(body[0]) ? body[0] : [];
  if (units.length) body = body.slice(1);

  const columns: FeedColumn[] = [], unused: string[] = [], taken = new Set<string>();
  let streams: string[] | null = null, massShares = false;
  header.forEach((cell, k) => {
    const values = body.map((r) => r[k] ?? "");
    const m = meaningOf(cell, names);
    if (!m) { if (cell !== "" && typeof cell === "string" && values.some((v) => v !== "")) unused.push(cell); return; }
    if (m.field === "stream") { streams ??= values.map(String); return; }
    const key = m.component ?? m.field;
    if (values.every((v) => v === "")) return; // a title that reads like a name
    if (taken.has(key)) return; // the first of two columns counts: mole before mass fractions in this app's own table
    taken.add(key);
    if (m.field === "composition" && m.mass) massShares = true;
    columns.push({ header: String(cell), field: m.field, component: m.component, unit: unitOf(String(units[k] ?? "")) ?? m.unit, values });
  });
  if (!streams) { // names without a header: the first column that is text and not used
    const free = header.findIndex((cell, k) => !meaningOf(cell, names) && body.some((r) => typeof r[k] === "string" && r[k] !== "" && Number.isNaN(numberOf(r[k], "."))));
    if (free >= 0) { streams = body.map((r) => String(r[free] ?? "")); const at = unused.indexOf(String(header[free])); if (at >= 0) unused.splice(at, 1); }
  }
  // Lines without any value (notes below the table) are no feeds.
  const kept = body.map((_, r) => r).filter((r) => columns.some((c) => { const v = numberOf(c.values[r], "."); return v !== null && !(Number.isNaN(v) && !/\d/.test(String(c.values[r]))); }));
  if (!columns.length || !kept.length) return null;
  const pick = <T,>(list: T[]) => kept.map((r) => list[r]);
  const shares = columns.find((c) => c.field === "composition" && c.unit)?.unit;
  return {
    streams: streams ? pick(streams) : kept.map((_, k) => String(k + 1)),
    columns: columns.map((c) => ({ ...c, values: pick(c.values) })),
    unused,
    basis: shares && FEED_UNITS[shares].dimension !== "fraction" ? "flow" : massShares ? "mass" : "mole",
    decimal: guessDecimal(columns.flatMap((c) => c.values)),
  };
}

export type Note = { key: string; params?: Record<string, string | number> };
export interface FeedRow { name: string; state: StreamState; notes: Note[] }
export interface Choices {
  decimal: "." | ",";
  basis: Basis;
  units: { temperature: string; pressure: string; flow: string; composition: string };
}

const positive = (v: number) => v > 0;

/** The state one line of the table gives a feed. `before` completes what the table leaves out. */
export function feedState(table: FeedTable, row: number, choices: Choices, components: Component[], before: StreamState = {}): FeedRow {
  const notes: Note[] = [], state: StreamState = {};
  const column = (field: Field) => table.columns.find((c) => c.field === field);
  const read = (c: FeedColumn | undefined): number | null => {
    if (!c) return null;
    const v = numberOf(c.values[row], choices.decimal);
    if (v !== null && !Number.isFinite(v)) { notes.push({ key: "not_a_number", params: { column: c.header, text: String(c.values[row]) } }); return null; }
    return v;
  };
  for (const [field, unit] of [["temperature", "K"], ["pressure", "Pa"]] as const) {
    const v = read(column(field));
    if (v === null) continue;
    const si = toSI(column(field)!.unit ?? choices.units[field], v);
    if (positive(si)) state[field] = { value: si, unit };
    else notes.push({ key: "below_zero", params: { column: column(field)!.header } });
  }
  const vapor = read(column("vapor_fraction"));
  if (vapor !== null) {
    const share = column("vapor_fraction")!.unit === "%" && typeof column("vapor_fraction")!.values[row] === "string" && !String(column("vapor_fraction")!.values[row]).includes("%") ? vapor / 100 : vapor;
    if (state.temperature) notes.push({ key: "vapor_fraction_left_out" });
    else if (share >= 0 && share <= 1) state.vapor_fraction = { value: share, unit: "1" };
    else notes.push({ key: "vapor_fraction_range" });
  }

  // Composition: shares add up to 1 or to 100; component flows give the total as well.
  const parts = table.columns.filter((c) => c.field === "composition");
  const shares: Record<string, number> = {};
  for (const c of parts) { const v = read(c); if (v !== null) shares[c.component!] = v; }
  const sum = Object.values(shares).reduce((a, b) => a + b, 0);
  let flowDone = false;
  if (Object.values(shares).some((v) => v < 0)) notes.push({ key: "negative_share" });
  else if (Object.keys(shares).length && !(sum > 0)) notes.push({ key: "empty_composition" });
  else if (sum > 0) {
    const unit = choices.basis === "flow" ? parts[0].unit && FEED_UNITS[parts[0].unit].dimension !== "fraction" ? parts[0].unit : choices.units.composition : "1";
    const scale = Math.abs(sum - 100) <= 5 ? 100 : 1;
    const byMass = choices.basis === "mass" || (choices.basis === "flow" && FEED_UNITS[unit].dimension === "mass_flow");
    const normal = Object.fromEntries(Object.entries(shares).map(([id, v]) => [id, v / sum]));
    const missing = components.filter((c) => normal[c.id] && meanMolarMass({ [c.id]: 1 }, components) !== undefined && !Number.isFinite(meanMolarMass({ [c.id]: 1 }, components)!));
    if (choices.basis !== "flow" && Math.abs(sum / scale - 1) > 0.05) notes.push({ key: "sum_is_wrong", params: { sum: Number(sum.toPrecision(4)) } });
    else if (byMass && missing.length) notes.push({ key: "no_molar_mass", params: { names: missing.map((c) => c.name).join(", ") } });
    else {
      if (choices.basis !== "flow" && Math.abs(sum / scale - 1) > 1e-6) notes.push({ key: "scaled", params: { sum: Number((sum / scale).toPrecision(5)) } });
      state.mole_fractions = byMass ? moleFractions(normal, components) : normal;
      if (choices.basis === "flow") {
        const total = toSI(unit, sum);
        state.molar_flow = { value: byMass ? total / meanMolarMass(state.mole_fractions, components)! : total, unit: "mol/s" };
        flowDone = true;
      }
    }
  }

  const flow = flowDone ? null : read(column("flow"));
  if (flowDone && column("flow")) notes.push({ key: "flow_from_parts" });
  if (flow !== null) {
    const unit = column("flow")!.unit ?? choices.units.flow;
    const si = toSI(unit, flow);
    if (si < 0) notes.push({ key: "below_zero", params: { column: column("flow")!.header } });
    else if (FEED_UNITS[unit].dimension === "molar_flow") state.molar_flow = { value: si, unit: "mol/s" };
    else {
      const mean = meanMolarMass(state.mole_fractions ?? before.mole_fractions ?? {}, components);
      if (mean && Number.isFinite(mean)) state.molar_flow = { value: si / mean, unit: "mol/s" };
      else notes.push({ key: "mass_needs_composition" });
    }
  }
  return { name: table.streams[row], state, notes };
}

/** What a feed holds after the table was applied: fields the table does not give stay. */
export function merged(before: StreamState, state: StreamState): StreamState {
  const next = { ...before, ...state };
  if (state.temperature) delete next.vapor_fraction;
  else if (state.vapor_fraction) delete next.temperature;
  return next;
}

/** The feeds of a flowsheet as a table to fill in, in the layout this module reads. */
export function templateRows(feeds: { name: string; state: StreamState }[], components: Component[], basis: "mole" | "mass", show: (field: "temperature" | "pressure" | "molar_flow", si: number) => number) {
  return feeds.map(({ name, state }) => {
    const x = state.mole_fractions ?? {};
    const shares = basis === "mass" ? massFractions(x, components) : x;
    const cell = (field: "temperature" | "pressure" | "molar_flow") => (state[field] ? show(field, state[field]!.value) : null);
    return [name, cell("temperature"), cell("pressure"), cell("molar_flow"), ...components.map((c) => shares[c.id] ?? null)];
  });
}
