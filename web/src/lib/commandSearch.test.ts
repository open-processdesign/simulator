import { describe, expect, it } from "vitest";
import { createInstance } from "i18next";
import { en, tr } from "@/i18n/locales";
import { commands } from "./commands";
import { foldText, searchEntries, SYNONYMS, type SearchEntry } from "./commandSearch";

describe("foldText", () => {
  it("folds Turkish i variants and letters regardless of locale", () => {
    expect(foldText("SICAKLIK")).toBe("sicaklik");
    expect(foldText("sıcaklık")).toBe("sicaklik");
    expect(foldText("sicaklik")).toBe("sicaklik");
    expect(foldText("ISI")).toBe("isi");
    expect(foldText("ısı")).toBe("isi");
    expect(foldText("isi")).toBe("isi");
    expect(foldText("İ")).toBe("i");
    expect(foldText("I")).toBe("i");
    expect(foldText("ı")).toBe("i");
    expect(foldText("i")).toBe("i");
    expect(foldText("ŞÇĞÖÜ şçğöü")).toBe("scgou scgou");
    expect(foldText("café résumé naïve")).toBe("cafe resume naive");
  });

  it("drops apostrophes and collapses other punctuation to single spaces", () => {
    expect(foldText("Excel'e aktar")).toBe("excele aktar");
    expect(foldText("Excel’e aktar")).toBe("excele aktar");
    expect(foldText("  (T-101),  A/B!  ")).toBe("t 101 a b");
    expect(foldText("---")).toBe("");
  });

  it("preserves Arabic, Hindi vowel signs, Chinese, Japanese and Korean text", () => {
    expect(foldText("درجة الحرارة")).toBe("درجة الحرارة");
    expect(foldText("कूलर")).toBe("कूलर");
    expect(foldText("कूलर")).not.toBe(foldText("कलर"));
    expect(foldText("तापमान")).toBe("तापमान");
    expect(foldText("ポンプ")).toBe("ポンプ");
    expect(foldText("熱交換器")).toBe("熱交換器");
    expect(foldText("蒸馏塔")).toBe("蒸馏塔");
    expect(foldText("증류탑")).toBe("증류탑");
  });
});

describe("SYNONYMS", () => {
  it("contains only ids that exist in commands", () => {
    for (const id of Object.keys(SYNONYMS)) {
      if (id.startsWith("charts.")) {
        const key = id.slice("charts.".length);
        expect(Object.prototype.hasOwnProperty.call(commands.charts, key), id).toBe(true);
      } else {
        expect(id).not.toBe("charts");
        expect(Object.prototype.hasOwnProperty.call(commands, id), id).toBe(true);
      }
    }
  });

  it("includes required synonyms and stays within size and count limits", () => {
    expect(SYNONYMS.chart).toContain("grafik çek");
    expect(SYNONYMS.chart).toContain("plot");
    expect(SYNONYMS.excel).toContain("Excel'e aktar");
    expect(SYNONYMS.selected).toContain("tek çöz");
    for (const list of Object.values(SYNONYMS)) {
      expect(list?.length ?? 0).toBeLessThanOrEqual(6);
    }
    expect(new TextEncoder().encode(JSON.stringify(SYNONYMS)).length).toBeLessThan(2500);
  });
});

describe("searchEntries", () => {
  it("indexes every registered command by its published English and Turkish name", async () => {
    const i18n = createInstance();
    await i18n.init({ lng: "en", fallbackLng: false, resources: { en: { translation: en }, tr: { translation: tr } } });
    const registered = [...Object.entries(commands).flatMap(([id, cmd]) => "name" in cmd ? [[id, cmd] as const] : []),
      ...Object.entries(commands.charts).map(([id, cmd]) => [`charts.${id}`, cmd] as const)];
    const entries: SearchEntry[] = registered.map(([id, cmd]) => ({
      id, kind: "command", names: ["en", "tr"].map(lng => i18n.t(cmd.name, { lng })),
    }));
    for (const entry of entries) for (const name of entry.names) {
      expect(searchEntries(entries, name), `${entry.id}: ${name}`).toContain(entry);
    }
  });
  const sample: readonly SearchEntry[] = [
    { id: "chart", kind: "command", names: ["Create chart", "Grafik oluştur"] },
    { id: "excel", kind: "command", names: ["Excel"] },
    { id: "selected", kind: "command", names: ["Run selected", "Seçileni çalıştır"] },
    { id: "run", kind: "command", names: ["Run", "Çalıştır"] },
    { id: "save", kind: "command", names: ["Save as file", "Dosya olarak kaydet"] },
  ];

  it("returns original order up to limit for empty query and removes duplicates", () => {
    const withDup: SearchEntry[] = [sample[0], sample[1], sample[0], sample[2]];
    expect(searchEntries(withDup, "", 2).map((e) => e.id)).toEqual(["chart", "excel"]);
    expect(searchEntries(withDup, "   ").map((e) => e.id)).toEqual(["chart", "excel", "selected"]);
    expect(searchEntries(withDup, "chart", 5).map((e) => e.id)).toEqual(["chart"]);
    expect(searchEntries(withDup, "chart", 0)).toEqual([]);
  });

  it("returns empty array for an unknown word", () => {
    expect(searchEntries(sample, "zzzznotfound")).toEqual([]);
  });

  it("requires every query word in the same name or synonym", () => {
    expect(searchEntries(sample, "save kaydet")).toEqual([]);
    expect(searchEntries(sample, "chart plot")).toEqual([]);
    expect(searchEntries(sample, "grafik olustur").map((e) => e.id)).toEqual(["chart"]);
    expect(searchEntries(sample, "olustur grafik").map((e) => e.id)).toEqual(["chart"]);
  });

  it("ranks exact, starts-with, word-starts-with, contained, name over synonym, length, order", () => {
    const entries: SearchEntry[] = [
      { id: "contained", kind: "unit", names: ["Superheat"] },
      { id: "word", kind: "unit", names: ["Pipe heat"] },
      { id: "startLong", kind: "unit", names: ["Heater cooler"] },
      { id: "startA", kind: "unit", names: ["Heat A"] },
      { id: "startB", kind: "unit", names: ["Heat B"] },
      { id: "exact", kind: "unit", names: ["Heat"] },
    ];
    expect(searchEntries(entries, "heat").map((e) => e.id)).toEqual([
      "exact",
      "startA",
      "startB",
      "startLong",
      "word",
      "contained",
    ]);

    const nameVsSynonym: SearchEntry[] = [
      { id: "chart", kind: "command", names: ["Create chart", "Grafik oluştur"] },
      { id: "plotUnit", kind: "unit", names: ["Plot"] },
    ];
    expect(searchEntries(nameVsSynonym, "plot").map((e) => e.id)).toEqual(["plotUnit", "chart"]);

    const unitNotCommand: SearchEntry[] = [
      { id: "chart", kind: "unit", names: ["Column"] },
    ];
    expect(searchEntries(unitNotCommand, "plot")).toEqual([]);
  });

  it("finds required command synonyms", () => {
    expect(searchEntries(sample, "grafik çek").map((e) => e.id)).toEqual(["chart"]);
    expect(searchEntries(sample, "plot").map((e) => e.id)).toEqual(["chart"]);
    expect(searchEntries(sample, "Excel'e aktar").map((e) => e.id)).toEqual(["excel"]);
    expect(searchEntries(sample, "tek çöz").map((e) => e.id)).toEqual(["selected"]);
  });

  it("matches equipment tags with or without separators", () => {
    const tags: SearchEntry[] = [
      { id: "flash", kind: "unit", names: ["Flash T-101"] },
      { id: "t1010", kind: "unit", names: ["T-1010"] },
      { id: "t101", kind: "unit", names: ["T-101"] },
      { id: "t202", kind: "unit", names: ["T-202"] },
    ];
    expect(searchEntries(tags, "t101").map((e) => e.id)).toEqual(["t101", "t1010", "flash"]);
    expect(searchEntries(tags, "t 101").map((e) => e.id)).toEqual(["t101", "t1010", "flash"]);
    expect(searchEntries(tags, "T-101").map((e) => e.id)).toEqual(["t101", "t1010", "flash"]);
  });

  it("finds Arabic, Hindi and Japanese names", () => {
    const entries: SearchEntry[] = [
      { id: "ar", kind: "page", names: ["درجة الحرارة"] },
      { id: "hi", kind: "unit", names: ["कूलर"] },
      { id: "hi2", kind: "unit", names: ["कलर"] },
      { id: "ja", kind: "unit", names: ["ポンプ"] },
    ];
    expect(searchEntries(entries, "درجة الحرارة").map((e) => e.id)).toEqual(["ar"]);
    expect(searchEntries(entries, "कूलर").map((e) => e.id)).toEqual(["hi"]);
    expect(searchEntries(entries, "ポンプ").map((e) => e.id)).toEqual(["ja"]);
  });

  it("applies limit to ranked results", () => {
    expect(searchEntries(sample, "run", 1).map((e) => e.id)).toEqual(["run"]);
  });
});
