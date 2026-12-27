/** What a program can check in a translation (T1433). English is the measure; each problem names the key of the text. */
export type Texts = { [key: string]: unknown };
export interface Problem { key: string; what: "missing" | "unexpected" | "placeholder" | "number" | "symbol" | "unit"; detail: string }

/** All texts by their key; entries of a list by their number. */
export function flat(texts: Texts, prefix = ""): Record<string, string> {
  return Object.fromEntries(Object.entries(texts).flatMap(([k, v]) =>
    v && typeof v === "object" ? Object.entries(flat(v as Texts, `${prefix}${k}.`)) : [[prefix + k, String(v)]]));
}

const PLURAL = /_(zero|one|two|few|many|other)$/;

/** The key in English that a key of another language belongs to: a language can have more forms of the plural, or fewer. */
export function englishKeys(english: Record<string, string>, language: string): Record<string, string> {
  const forms = new Intl.PluralRules(language).resolvedOptions().pluralCategories;
  const out: Record<string, string> = {};
  for (const key of Object.keys(english)) {
    const base = key.replace(PLURAL, "");
    if (base === key || !english[`${base}_other`]?.includes("{{count}}")) out[key] = key;
    else for (const form of forms) out[`${base}_${form}`] = `${base}_${form}` in english ? `${base}_${form}` : `${base}_other`;
  }
  return out;
}

const placeholders = (s: string) => [...new Set(s.match(/\{\{.*?\}\}/g))].sort().join(" ");
const bare = (s: string) => s.replace(/\{\{.*?\}\}|https?:\/\/\S+/g, " ").replace(/(\d)[\u00a0\u202f](?=\d{3}(?!\d))/g, "$1,") // 1 000 is 1,000
  .replace(/[\u00a0\u202f]/g, " ");
const point = (s: string) => s.replace(/(\d),(?=\d)/g, "$1.");
const numbers = (s: string) => point(bare(s)).match(/(?<![\p{L}\d.])\d+(?:\.\d+)*/gu) ?? [];
/** Signs that belong to formulas and units: indices, exponents, Greek letters, degrees and signs of mathematics. */
const SIGN = "₀-₉ₐ-ₜ⁰¹²³⁴-ⁿα-ωΑ-Ω°√Σ∫∂∇·";
const symbols = (s: string) => bare(s).match(new RegExp(`[A-Za-z0-9/^*().,]*[${SIGN}][A-Za-z0-9/^*().,${SIGN}]*`, "gu")) ?? [];
const trimmed = (s: string) => s.replace(/^[(.,]+|[).,]+$/g, "");
const brackets = (s: string) => [...bare(s).matchAll(/\[([^\]]+)\]/g)].flatMap(([, inside]) => inside.split(/[\s/·()]+/)).filter(Boolean);
/** Words between square brackets that may be translated; everything else there is a unit. */
const WORDS = /^(?:\p{L}{4,}|or|dry|air|cat|vol|bed|day)$/u;

/** `own`: how this language writes units that it does not write as English does. */
export function checkTexts(english: Texts, other: Texts, language: string, own: Record<string, string> = {}): Problem[] {
  const en = flat(english), texts = flat(other), source = englishKeys(en, language);
  const problems: Problem[] = [];
  const say = (key: string, what: Problem["what"], detail: string) => problems.push({ key, what, detail });
  const units = (s: string) => s.replace(/[A-Za-z]+/g, (w) => own[w] ?? w);
  for (const key of Object.keys(texts)) if (!(key in source)) say(key, "unexpected", texts[key]);
  for (const [key, from] of Object.entries(source)) {
    const text = texts[key], original = en[from];
    if (text === undefined) { say(key, "missing", original); continue; }
    if (placeholders(original) !== placeholders(text)) say(key, "placeholder", `${placeholders(original)} / ${placeholders(text)}`);
    const there: string[] = numbers(text);
    for (const n of numbers(original)) if (!there.includes(n)) say(key, "number", n);
    const inside = point(bare(text)).normalize();
    for (const s of symbols(original).map(trimmed)) {
      const sign = point(s).normalize();
      if (!inside.includes(sign) && !inside.includes(units(sign))) say(key, "symbol", s);
    }
    const kept = brackets(text);
    for (const u of brackets(original)) if (!WORDS.test(u) && !kept.includes(u) && !kept.join("/").includes(own[u] ?? u)) say(key, "unit", u);
  }
  return problems;
}
