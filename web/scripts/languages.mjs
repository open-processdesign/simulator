/**
 * What is missing or doubtful in a further language (T1436): `npm run languages -- es`, or all of them without a name.
 * Needs no browser. The tests hold what must be right; this also lists what only a reader can judge.
 */
import { readFileSync } from "node:fs";
import { checkTexts } from "../src/i18n/check.ts";
import { translated } from "../src/i18n/further.ts";
import { checkGlossary, looseTerms } from "../src/i18n/glossary.ts";
import { isFurther, LANGUAGES, UNIT_WORDS } from "../src/i18n/languages.ts";
import { textsOf } from "../src/i18n/plugin.ts";

const [asked, file] = process.argv.slice(2);
const english = textsOf("en").all;
for (const language of asked ? [asked] : LANGUAGES.filter(isFurther)) {
  const own = JSON.parse(readFileSync(file ?? new URL(`../locales/more/${language}.json`, import.meta.url), "utf8"));
  const { all, missing, unused } = translated(english, own, language);
  const list = (title, lines) => { console.log(`${language}: ${lines.length} ${title}`); for (const line of lines.slice(0, 200)) console.log(`  ${line}`); };
  list("texts without a translation, shown in English", missing);
  list("translations of sentences that the app no longer has", unused);
  list("mistakes", [...checkTexts(english, all, language, UNIT_WORDS[language]).map((p) => `${p.what} ${p.key}: ${p.detail}`), ...checkGlossary(own, language)]);
  list("sentences without the term of the glossary, to read", looseTerms(own, language));
}
