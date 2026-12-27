import data from "../../locales/glossary.json" with { type: "json" };
import type { Translation } from "./further.ts";

/** Terms with one translation in each planned language, and words that every language keeps as they are (T1435). */
export type Term = { en: string; source: string } & Record<string, string>;
export const GLOSSARY = data as unknown as { sources: Record<string, string>; kept: string[]; terms: Term[] };

const same = (a: string, b: string) => a.toLowerCase().trim() === b.toLowerCase().trim();
const word = (w: string) => new RegExp(`(?<![\\p{L}\\d])${w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![\\p{L}\\d])`, "u");
const names = GLOSSARY.kept.map((w) => [w, word(w)] as const);
/** Beginning of each longer word, which stays when a word is inflected; scripts without spaces keep the whole term. */
const stems = (term: string) => (/^[\p{Script=Latin}\s'’-]+$/u.test(term) ? term.toLowerCase().split(/[\s'’-]+/).filter((w) => w.length > 3).map((w) => w.slice(0, Math.max(4, w.length - 3))) : [term]);

/** A kept word that was translated, and a term that stands alone and was translated in another way. */
export function checkGlossary({ texts, places = {} }: Translation, language: string): string[] {
  const kept = Object.entries(texts).flatMap(([from, to]) => names.filter(([w, find]) => find.test(from) && !to.includes(w)).map(([w]) => `kept word ${w}: ${from} / ${to}`));
  const terms = GLOSSARY.terms.flatMap((t) => Object.entries(texts).filter(([from, to]) => same(from, t.en) && !same(to, t[language])).map(([from, to]) => `term ${from}: ${to}, in the glossary ${t[language]}`));
  return [...kept, ...terms, ...Object.keys(places).filter((k) => !places[k]).map((k) => `empty ${k}`)];
}

/** Sentences that hold a term but not its translation. A sentence can be right without it, so this is a list to read, not an error. */
export function looseTerms({ texts }: Translation, language: string): string[] {
  const terms = GLOSSARY.terms.map((t) => [t, word(t.en)] as const);
  return Object.entries(texts).flatMap(([from, to]) => terms.filter(([t, find]) => find.test(from.toLowerCase()) && !stems(t[language]).every((s) => to.toLowerCase().includes(s))).map(([t]) => `${t.en}: ${to}`));
}
