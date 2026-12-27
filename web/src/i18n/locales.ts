import baseEn from "@locales/en.json";
import baseTr from "@locales/tr.json";
import tools from "@locales/tools.json";
import { translated, type Translation } from "./further";
import { LANGUAGES, type Language } from "./languages";
import { withPairs, type Pairs } from "./pairs";

export { withPairs, type Pair, type Pairs } from "./pairs";

/** Both languages at once, for the tests; the app loads one (index.ts). */
export const en = withPairs(baseEn, tools as unknown as Pairs, 0) as typeof baseEn;
export const tr = withPairs(baseTr, tools as unknown as Pairs, 1) as typeof baseTr;

const more = import.meta.glob<Translation>("../../locales/more/*.json", { eager: true, import: "default" });
/** The file of a further language. */
export const translationOf = (language: string) => more[`../../locales/more/${language}.json`];
/** The texts of every language, as the site has them. */
export const LOCALES = Object.fromEntries(LANGUAGES.map((l) => [l, l === "en" ? en : l === "tr" ? tr : translated(en, translationOf(l), l).all])) as Record<Language, typeof en>;
