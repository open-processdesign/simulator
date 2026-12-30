import { describe, expect, it } from "vitest";
import { checkTexts, englishKeys, flat } from "./check";
import { LANGUAGES, UNIT_WORDS } from "./languages";
import { LOCALES } from "./locales";

const { en, ...others } = LOCALES;

const files = import.meta.glob<Record<string, unknown>>("../../locales/more/*.json", { eager: true, import: "default" });

describe("texts of every language (T1433)", () => {
  it.each(Object.keys(files))("%s holds its translations where the app reads them", (file) => {
    expect(Object.keys(files[file]).filter((key) => !["about", "texts", "plurals", "places"].includes(key))).toEqual([]);
  });

  it.each(LANGUAGES.filter((l) => l !== "en"))("%s has all texts, and keeps placeholders, numbers, formulas and units", (language) => {
    expect(checkTexts(en, others[language as keyof typeof others], language, UNIT_WORDS[language]).map((p) => `${p.what} ${p.key}: ${p.detail}`)).toEqual([]);
  });

  it("finds each kind of mistake", () => {
    const original = { a: "Feed at {{t}}", b: "Below 0.95 T_c", c: "CO₂ in m³/h", d: "Speed [rpm]", e: "gone", n_one: "{{count}} unit", n_other: "{{count}} units" };
    const wrong = { a: "Besleme {{x}}", b: "0,59 T_c altında", c: "CO2, m³/h", d: "Hız [tur]", f: "?", n_one: "{{count}} ünite", n_other: "{{count}} ünite" };
    expect(checkTexts(original, wrong, "tr").map((p) => `${p.what} ${p.key}`)).toEqual(["unexpected f", "placeholder a", "number b", "symbol c", "unit d", "missing e"]);
    expect(checkTexts(original, { ...original, b: "0,95 T_c altında", d: "Hız [dev/dk]" }, "tr", { rpm: "dev/dk" })).toEqual([]);
  });

  it("asks for the forms of the plural that a language has", () => {
    const keys = flat({ n_one: "{{count}} unit", n_other: "{{count}} units", plain: "x" });
    expect(Object.keys(englishKeys(keys, "pl")).sort()).toEqual(["n_few", "n_many", "n_one", "n_other", "plain"]);
    expect(Object.keys(englishKeys(keys, "ja"))).toEqual(["n_other", "plain"]);
  });
});
