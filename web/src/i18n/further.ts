import { englishKeys, flat, type Texts } from "./check.ts";

/**
 * File of a further language (T1434). The texts go by the English sentence, not by its key: a sentence that stands in several
 * places is translated once, and when the English changes its translation is no longer used instead of saying something else.
 */
export interface Translation {
  /** Who made it and how, for the reader of the file. */
  about?: string;
  /** English text to translation. */
  texts: Record<string, string>;
  /** Forms of the plural besides those of English, by the English text for many. */
  plurals?: Record<string, Record<string, string>>;
  /** Places where the same English words mean something else, by key. */
  places?: Record<string, string>;
}

/** All texts for one language: the English ones, replaced where the file has a translation. `missing` holds the keys that stay English. */
export function translated(english: Texts, { texts, plurals = {}, places = {} }: Translation, language: string): { all: Texts; missing: string[]; unused: string[] } {
  const en = flat(english), all = structuredClone(english) as Texts, missing: string[] = [], used = new Set<string>();
  const keys = englishKeys(en, language);
  for (const [key, from] of Object.entries(keys)) {
    const original = en[from], form = key === from ? undefined : plurals[original]?.[key.slice(key.lastIndexOf("_") + 1)];
    const text = places[key] ?? form ?? texts[original];
    used.add(original);
    if (text === undefined) missing.push(key);
    const path = key.split("."), last = path.pop()!;
    (path.reduce((at, part) => at[part] as Texts, all))[last] = text ?? original;
  }
  // A language without the singular of English, such as Japanese, does not get it.
  for (const key of Object.keys(en).filter((k) => !(k in keys))) {
    const path = key.split("."), last = path.pop()!;
    delete (path.reduce((at, part) => at[part] as Texts, all))[last];
  }
  return { all, missing, unused: [...Object.keys(texts), ...Object.keys(plurals)].filter((text) => !used.has(text)) };
}
