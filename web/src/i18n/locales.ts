import baseEn from "@locales/en.json";
import baseTr from "@locales/tr.json";
import tools from "@locales/tools.json";

/** Texts of the calculators and unit models (D500): each leaf of `tools.json` holds the English and the Turkish text side by side, or a list of such pairs. */
export type Pair = [en: string, tr: string];
export type Pairs = { [key: string]: Pair | Pair[] | Pairs };
type Texts = { [key: string]: unknown };

const isList = (v: unknown): v is Pair[] => Array.isArray(v) && (v.length === 0 || Array.isArray(v[0]));
const isPair = (v: unknown): v is Pair | Pair[] => Array.isArray(v);

/** A copy of `base` with the texts of one language added; a text that is already there is never replaced. */
export function withPairs(base: Texts, pairs: Pairs, language: 0 | 1): Texts {
  const out: Texts = { ...base };
  for (const [key, value] of Object.entries(pairs)) {
    if (!isPair(value)) out[key] = withPairs((out[key] as Texts | undefined) ?? {}, value, language);
    else if (key in out) throw new Error(`the text "${key}" of tools.json exists already`);
    else out[key] = isList(value) ? value.map((pair) => pair[language]) : value[language];
  }
  return out;
}

export const en = withPairs(baseEn, tools as unknown as Pairs, 0) as typeof baseEn;
export const tr = withPairs(baseTr, tools as unknown as Pairs, 1) as typeof baseTr;
