import { describe, expect, it } from "vitest";
import i18n, { LANGUAGES } from "@/i18n";
import { decimalSign } from "@/lib/format";
import { emptyFlowsheet, type Flowsheet } from "@/opd/types";
import { csvSigns, resultsCsv } from "@/results/csv";
import type { RunResults } from "@/state/RunProvider";
import { conversion, kindOf } from "@/units/units";
import { flowsheetSvg } from "./figure";
import { buildReport, type Units } from "./model";
import { standardParts } from "./parts";
import { reportDocx, reportHtml } from "./render";

const q = (value: number, unit: string) => ({ value, unit });
const doc: Flowsheet = { ...emptyFlowsheet("Flash"), components: [{ id: "benzene", name: "benzene", cas: "71-43-2" }],
  units: [{ id: "FEED", type: "feed" }, { id: "F-1", type: "flash" }], streams: [{ id: "S1", from: { unit: "FEED", port: "out" }, to: { unit: "F-1", port: "in" } }],
  layout: { FEED: { x: 0, y: 0 }, "F-1": { x: 200, y: 0 } } };
// Display-only numbers; real ones come from the engine.
const results: RunResults = { engine: "reference", engine_version: "x", converged: true, units: { "F-1": { duty: q(1653369, "W") } },
  streams: { S1: { temperature: q(350.25, "K"), pressure: q(101325, "Pa"), molar_flow: q(1234.5, "mol/s"), vapor_fraction: q(0, "1"), mole_fractions: { benzene: 1 } } } };
const units: Units = { unit: (n) => conversion(kindOf(n), "METRIC").unit, digits: (n) => conversion(kindOf(n), "METRIC").digits, toDisplay: (n, v) => conversion(kindOf(n), "METRIC").toDisplay(v) };
const read = (text: string, decimal: string) => Number([...text].filter((c) => /[\d-]/.test(c) || c === decimal).join("").replace(decimal, "."));

describe.each(LANGUAGES)("report and table in %s (T1433)", (language) => {
  it("print and Word hold the same numbers as in English, and no key instead of a text", async () => {
    await i18n.changeLanguage("en");
    const english = buildReport(doc, results, [], i18n.t, units, "en");
    await i18n.changeLanguage(language);
    const report = buildReport(doc, results, [], i18n.t, units, language);
    const numbers = (r: typeof report, l: string) => [...r.streams.rows.slice(1).map((row) => read(row[2], decimalSign(l))), read(r.units[0].table.rows[0][1], decimalSign(l))];
    expect(numbers(report, language)).toEqual(numbers(english, "en"));
    const parts = standardParts(report, flowsheetSvg(doc));
    const html = reportHtml(report, parts, language);
    expect(html).toContain(`<html lang="${language}" dir="${language === "ar" ? "rtl" : "ltr"}">`);
    expect(html.replace(/<style>[\s\S]*?<\/style>/, "").replace(/<[^>]*>/g, "\n")).not.toMatch(/\b[a-z_]+\.[a-z_]+\.[a-z_]+\b/);
    expect((await reportDocx(report, parts)).size).toBeGreaterThan(1000);
  });

  it("a table for a spreadsheet can be read back", async () => {
    await i18n.changeLanguage(language);
    const { separator, decimal } = csvSigns(language);
    expect(separator).not.toBe(decimal);
    const csv = resultsCsv(doc, results, { separator, decimal, label: (k) => i18n.t(k), unit: units.unit, toDisplay: units.toDisplay });
    const row = csv.split(/\r?\n/).map((l) => l.split(separator)).find((cells) => cells[0] === i18n.t("flowsheet.specs.temperature"))!;
    expect(read(row[2], decimal)).toBeCloseTo(77.1, 6);
  });
});
