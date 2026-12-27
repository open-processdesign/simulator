import { describe, expect, it } from "vitest";
import { checkGlossary, GLOSSARY, looseTerms } from "./glossary";
import { isFurther, LANGUAGES } from "./languages";
import { translationOf } from "./locales";

/** Every language that is planned (T1436 to T1450), also before its texts are there. */
const PLANNED = ["es", "pt-BR", "de", "fr", "it", "pl", "nl", "id", "hi", "zh-Hans", "ja", "ko", "ar"];

describe("glossary (T1435)", () => {
  it("has every term once, with a source, in every planned language", () => {
    expect(new Set(GLOSSARY.terms.map((t) => t.en)).size).toBe(GLOSSARY.terms.length);
    for (const term of GLOSSARY.terms) {
      expect(GLOSSARY.sources[term.source], term.en).toBeTruthy();
      expect(PLANNED.filter((l) => !term[l]), term.en).toEqual([]);
    }
    expect(LANGUAGES.filter((l) => isFurther(l) && !PLANNED.includes(l))).toEqual([]);
  });

  it("reports a kept word that was translated and a term that was translated in another way", () => {
    const file = { texts: { "Heat exchanger": "Permutador de calor", Pump: "Bomba", "Use NRTL.": "Use NDL.", "Two heat exchangers": "Dos intercambiadores de calor", "The pump stops": "La máquina se para" } };
    expect(checkGlossary(file, "es")).toEqual(["kept word NRTL: Use NRTL. / Use NDL.", "term Heat exchanger: Permutador de calor, in the glossary intercambiador de calor"]);
    expect(looseTerms(file, "es")).toEqual(["heat exchanger: Permutador de calor", "pump: La máquina se para"]);
  });

  for (const language of LANGUAGES.filter(isFurther)) it(`${language} keeps to the glossary`, () => {
    expect(checkGlossary(translationOf(language), language)).toEqual([]);
  });
});
