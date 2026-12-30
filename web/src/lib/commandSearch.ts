import type { commands } from "./commands";

type CommandMap = typeof commands;
export type CommandId =
  | Exclude<keyof CommandMap, "charts">
  | `charts.${keyof CommandMap["charts"]}`;

export interface SearchEntry {
  id: string;
  kind: "command" | "unit" | "stream" | "page";
  names: readonly string[];
  place?: string;
}

export const SYNONYMS: Partial<Record<CommandId, readonly string[]>> = {
  duplicate: ["clone", "kopya"],
  remove: ["kaldır", "erase"],
  note: ["comment", "açıklama"],
  makeBlock: ["group", "subflowsheet", "grup"],
  dissolveBlock: ["ungroup", "grubu çöz"],
  arrange: ["auto layout", "otomatik düzenle"],
  fit: ["zoom fit", "ekrana sığdır"],
  focus: ["full screen", "tam ekran"],
  find: ["command palette", "bul"],
  save: ["download", "indir"],
  undo: ["revert"],
  excel: ["Excel'e aktar", "xlsx", "spreadsheet"],
  pdf: ["print", "yazdır"],
  word: ["docx"],
  datasheets: ["spec sheet", "veri föyü"],
  map: ["overview", "küçük harita"],
  explorer: ["tree", "proje ağacı"],
  pid: ["p&id"],
  thermo: ["property method", "eos", "özellik yöntemi"],
  balance: ["mass balance", "energy balance", "kütle denkliği"],
  profiles: ["temperature profile", "sıcaklık profili"],
  steps: ["trace", "equations", "denklemler"],
  economics: ["npv", "capex", "opex", "maliyet"],
  chart: ["grafik çek", "plot", "graph", "xy"],
  "charts.pin": ["freeze", "dondur"],
  "charts.image": ["screenshot", "resim"],
  "charts.xlsx": ["excel", "Excel'e aktar"],
  sensitivity: ["sweep", "parametric", "tarama"],
  targets: ["design spec", "adjust", "hedef"],
  optimiser: ["optimize", "minimize", "en iyileme"],
  runHistory: ["revisions", "versions", "sürüm"],
  regression: ["curve fit", "regresyon"],
  uncertainty: ["monte carlo"],
  dynamics: ["transient"],
  exchangerNetwork: ["pinch", "hen"],
  cashFlow: ["irr", "payback", "geri ödeme"],
  diagnostics: ["debug", "dof", "serbestlik"],
  run: ["solve", "simulate", "çöz"],
  selected: ["tek çöz", "solve selected", "run one"],
  cancelRun: ["cancel", "abort", "iptal"],
  phase: ["txy", "pxy", "vle", "xy"],
  phaseEnvelope: ["pt envelope", "kritik nokta"],
  pumpCurve: ["npsh"],
  library: ["database", "veri tabanı"],
  validation: ["benchmarks"],
  lessons: ["tutorial", "eğitim"],
  tour: ["guide", "rehber", "tur"],
  reportIssue: ["bug", "feedback", "hata bildir"],
};

// Map avoids prototype key lookups and unsafe indexing of the partial record.
const SYNONYM_MAP = new Map<string, readonly string[]>(
  Object.entries(SYNONYMS).filter(
    (pair): pair is [string, readonly string[]] => pair[1] !== undefined,
  ),
);

// Only Latin combining marks (U+0300-U+036F) are stripped so Hindi vowel signs,
// Arabic marks and Japanese voiced marks survive normalization.
export function foldText(text: string): string {
  return text
    .replace(/[\u0130\u0131]/g, "i")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/['’]/g, "")
    .replace(/[^\p{L}\p{M}\p{N}]+/gu, " ")
    .trim()
    .normalize("NFC");
}

function isCompactTag(value: string): boolean {
  return /\p{L}/u.test(value) && /\p{N}/u.test(value);
}

function wordMatches(word: string, text: string, compactText: string): boolean {
  if (text.includes(word)) return true;
  return isCompactTag(word) && compactText.includes(word);
}

function scoreFolded(
  text: string,
  foldedQuery: string,
  queryWords: readonly string[],
  compactQuery: string,
  tagQuery: boolean,
): number | null {
  if (!text) return null;
  const compactText = text.replace(/ /g, "");
  if (text === foldedQuery || (tagQuery && compactText === compactQuery)) return 0;
  if (text.startsWith(foldedQuery) || (tagQuery && compactText.startsWith(compactQuery))) return 1;
  if (text.split(" ").some((word) => word.startsWith(foldedQuery))) return 2;
  if (queryWords.every((word) => wordMatches(word, text, compactText))) return 3;
  return null;
}

interface Match {
  entry: SearchEntry;
  rank: number;
  isSynonym: number;
  length: number;
  index: number;
}

function isBetter(
  rank: number,
  isSynonym: number,
  length: number,
  best: Match | null,
): boolean {
  if (!best) return true;
  if (rank !== best.rank) return rank < best.rank;
  if (isSynonym !== best.isSynonym) return isSynonym < best.isSynonym;
  return length < best.length;
}

export function searchEntries(
  entries: readonly SearchEntry[],
  query: string,
  limit = 30,
): SearchEntry[] {
  if (limit <= 0) return [];
  const seen = new Set<string>();
  const foldedQuery = foldText(query);
  if (!foldedQuery) {
    const out: SearchEntry[] = [];
    for (const entry of entries) {
      const key = `${entry.kind}\0${entry.id}`;
      if (seen.has(key)) continue;
      seen.add(key);
      out.push(entry);
      if (out.length === limit) break;
    }
    return out;
  }

  const queryWords = foldedQuery.split(" ");
  const compactQuery = foldedQuery.replace(/ /g, "");
  const tagQuery = isCompactTag(compactQuery);
  const matches: Match[] = [];

  let index = 0;
  for (const entry of entries) {
    const currentIndex = index++;
    const key = `${entry.kind}\0${entry.id}`;
    if (seen.has(key)) continue;
    seen.add(key);

    let best: Match | null = null;
    let shortestName = Infinity;

    for (const name of entry.names) {
      const folded = foldText(name);
      if (folded && folded.length < shortestName) shortestName = folded.length;
      const rank = scoreFolded(folded, foldedQuery, queryWords, compactQuery, tagQuery);
      if (rank !== null && isBetter(rank, 0, folded.length, best)) {
        best = { entry, rank, isSynonym: 0, length: folded.length, index: currentIndex };
      }
    }

    if (entry.kind === "command") {
      const synonyms = SYNONYM_MAP.get(entry.id);
      if (synonyms) {
        const tieLength = Number.isFinite(shortestName) ? shortestName : 0;
        for (const synonym of synonyms) {
          const folded = foldText(synonym);
          const rank = scoreFolded(folded, foldedQuery, queryWords, compactQuery, tagQuery);
          if (rank !== null && isBetter(rank, 1, tieLength, best)) {
            best = { entry, rank, isSynonym: 1, length: tieLength, index: currentIndex };
          }
        }
      }
    }

    if (best) matches.push(best);
  }

  matches.sort((a, b) =>
    a.rank - b.rank
    || a.isSynonym - b.isSynonym
    || a.length - b.length
    || a.index - b.index,
  );
  return matches.slice(0, limit).map((match) => match.entry);
}
