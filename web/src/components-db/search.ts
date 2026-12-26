import data from "@/data/components.json";
import salts from "@/data/salts.json";

/** One entry of the component index (built by engine/scripts/build_component_index.py), or of the salts (build_salt_components.py). */
export interface ComponentEntry {
  cas: string;
  name: string;
  formula: string;
  mw: number; // g/mol
  tb?: number; // K, normal boiling point; salts have none
  synonyms: string[];
}

const SALTS: ComponentEntry[] = salts.components;
export const COMPONENTS: ComponentEntry[] = [...(data as { components: ComponentEntry[] }).components, ...SALTS];

/** Salts, strong bases and sulfuric acid: only the method for salt solutions (PITZER) takes them. */
export const SALT_CAS: ReadonlySet<string> = new Set(SALTS.map((c) => c.cas));
/** Everything that this method takes, with water and dissolved gases. */
export const SALT_SOLUTION: ReadonlySet<string> = new Set(salts.method);

export const COMPONENT_SOURCE: string = (data as { source: string }).source;

/** Without accents and capitals. I, İ, ı and i become one letter, so Turkish and English keyboards find the same. */
export const fold = (s: string) => s.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/ı/g, "i");
/** Turkish sources write "karbon dioksit" and "karbondioksit", "hekzan" and "heksan" for the same thing. */
const loose = (s: string) => fold(s).replace(/[\s-]+/g, "").replace(/kz/g, "ks");

const INDEX = COMPONENTS.map((entry) => ({
  entry,
  names: [entry.name, ...entry.synonyms].map(fold),
  formula: entry.formula.toLowerCase(),
}));

/** Turkish names by CAS number, the first one for display (data/turkish_names.json). */
export type TurkishNames = Readonly<Record<string, readonly string[]>>;

/** The names of a table in the two forms that are compared, made once. */
const prepared = new WeakMap<TurkishNames, Map<string, { names: string[]; loose: string[] }>>();
function prepare(turkish: TurkishNames) {
  let table = prepared.get(turkish);
  if (!table) prepared.set(turkish, table = new Map(Object.entries(turkish).map(([cas, own]) => [cas, { names: own.map(fold), loose: own.map(loose) }])));
  return table;
}
const NO_NAMES: TurkishNames = {};

/**
 * Search by name, synonym, CAS number or formula, and by Turkish name if these are given. Ranking:
 * exact match, then prefix, then word prefix, then substring; ties by shorter name.
 */
export function searchComponents(query: string, limit = 20, turkish: TurkishNames = NO_NAMES): ComponentEntry[] {
  const q = fold(query.trim());
  if (!q) return [];
  const exact = loose(query);
  const table = prepare(turkish);
  const scored: { entry: ComponentEntry; score: number }[] = [];
  for (const { entry, names: english, formula } of INDEX) {
    let score = 0;
    const own = table.get(entry.cas);
    const names = own ? [...english, ...own.names] : english;
    if (entry.cas === q || formula === q) score = 100;
    for (const name of names) {
      if (name === q) score = Math.max(score, 90);
      else if (name.startsWith(q)) score = Math.max(score, 70);
      else if (name.split(/[\s,-]+/).some((w) => w.startsWith(q))) score = Math.max(score, 50);
      else if (name.includes(q)) score = Math.max(score, 30);
    }
    if (exact && own) for (const name of own.loose) score = Math.max(score, name === exact ? 90 : name.startsWith(exact) ? 70 : 0);
    if (!score && entry.cas.startsWith(q)) score = 40;
    if (score) scored.push({ entry, score });
  }
  scored.sort((a, b) => b.score - a.score || a.entry.name.length - b.entry.name.length || a.entry.name.localeCompare(b.entry.name));
  return scored.slice(0, limit).map((s) => s.entry);
}

export function componentByCas(cas: string): ComponentEntry | undefined {
  return COMPONENTS.find((c) => c.cas === cas);
}
