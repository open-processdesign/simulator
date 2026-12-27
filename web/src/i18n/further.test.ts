import { afterAll, describe, expect, it } from "vitest";
import i18n from "i18next";
import { checkTexts, flat } from "./check";
import { translated, type Translation } from "./further";
import { en } from "./locales";

const english = { a: { feed: "Feed", unit: "Unit" }, unit: "Unit", list: ["First", "Second"], n_one: "{{count}} stage", n_other: "{{count}} stages", new: "A new text" };
const file: Translation = {
  texts: { Feed: "Zasilanie", Unit: "Aparat", First: "Pierwszy", Second: "Drugi", "{{count}} stage": "{{count}} stopień", "{{count}} stages": "{{count}} stopnia", "Old text": "Stary tekst" },
  plurals: { "{{count}} stages": { few: "{{count}} stopnie", many: "{{count}} stopni" } },
  places: { unit: "Jednostka" },
};

describe("a further language (T1434)", () => {
  afterAll(async () => { await i18n.changeLanguage("en"); });

  it("translates a sentence once, a place of its own, and every form of the plural", () => {
    const { all, missing, unused } = translated(english, file, "pl");
    expect(all).toMatchObject({ a: { feed: "Zasilanie", unit: "Aparat" }, unit: "Jednostka", list: ["Pierwszy", "Drugi"], n_few: "{{count}} stopnie", n_many: "{{count}} stopni", new: "A new text" });
    expect(missing).toEqual(["new"]);
    expect(unused).toEqual(["Old text"]);
    expect(checkTexts(english, all, "pl")).toEqual([]);
  });

  it("shows English for a text that nobody has translated yet, and works in the app with hardly any text", async () => {
    const { all, missing } = translated(en, { texts: { Flowsheet: "Schemat" } }, "pl");
    expect(checkTexts(en, all, "pl")).toEqual([]);
    expect(missing.length).toBeGreaterThan(8000);
    i18n.addResourceBundle("pl", "translation", all, true, true);
    await i18n.changeLanguage("pl");
    expect(i18n.t("steps.flowsheet")).toBe("Schemat");
    expect(i18n.t("steps.results")).toBe("Results");
    expect(Object.values(flat(en)).filter((text) => text === "Flowsheet").length).toBeGreaterThan(1);
  });
});
