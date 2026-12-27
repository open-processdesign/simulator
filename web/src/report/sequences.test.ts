import { beforeEach, describe, expect, it } from "vitest";
import i18n from "@/i18n";
import { conversion, KIND_NAMES, kindOf, type Kind } from "@/units/units";
import invented from "../../../engine/tests/data/sequence_reports.fixture.json";
import type { Units } from "./model";
import { reportDocx, reportHtml } from "./render";
import { figureText, figureValue, lineText, quantityName, sequenceReport, sourceText, type SequenceReport, type SequenceTexts } from "./sequences";

// Written by engine/tests/sequence_cases.py: invented numbers, one case for every kind of verdict.
const cases = invented as unknown as Record<string, SequenceReport>;
const of = (n: string) => conversion((KIND_NAMES as string[]).includes(n) ? (n as Kind) : kindOf(n), "METRIC"); // as in useUnits
const metric: Units = { unit: (n) => of(n).unit, digits: (n) => of(n).digits, toDisplay: (n, v) => of(n).toDisplay(v) };
const texts = (name: string, lang = "en"): SequenceTexts => ({ report: cases[name], t: i18n.t, units: metric, lang });
const reasons = (name: string, id: string, lang?: string) => {
  const own = texts(name, lang);
  return own.report.candidates.find((c) => c.id === id)!.reasons.map((r) => lineText(own, r, "reasons"));
};
const page = (name: string, lang = "en") => {
  const { model, parts } = sequenceReport(texts(name, lang), new Date("2026-12-27T12:00:00Z"));
  return reportHtml(model, parts, lang);
};

describe("report of a comparison of sequences (T1375)", () => {
  beforeEach(async () => { await i18n.changeLanguage("en"); });

  it("says why a candidate was rejected or accepted, with the numbers", () => {
    expect(reasons("costlier", "SEQ-2")).toEqual([
      "It costs 600,000 USD/year, SEQ-1 costs 500,000 USD/year. The difference of 100,000 USD/year is larger than its uncertainty of 50,000 USD/year."]);
    expect(reasons("costlier", "SEQ-1")).toEqual(["Lowest annual cost of the sequences that could be compared: 500,000 USD/year."]);
    expect(reasons("eliminated", "SEQ-2")[0]).toBe(
      "Left out by the screening: its estimated utility cost (180,000 USD/year) is higher than that of SEQ-1 (100,000 USD/year) by more than the error of the method (30%).");
    expect(reasons("not_converged", "SEQ-2")).toEqual([
      "The rigorous solution did not converge at T-2: the stages of the column could not be solved. This does not show that the targets are out of reach."]);
  });

  it("says that a small difference cannot be distinguished, in both languages", async () => {
    expect(reasons("indistinguishable", "SEQ-1")).toEqual([
      "Cannot be distinguished from SEQ-2: the difference of 40,000 USD/year is not larger than its uncertainty of 50,000 USD/year."]);
    await i18n.changeLanguage("tr");
    expect(reasons("indistinguishable", "SEQ-1", "tr")).toEqual([
      "SEQ-2 ile ayırt edilemiyor: aradaki 40.000 USD/yıl fark, belirsizliğinden (50.000 USD/yıl) büyük değil."]);
    expect(page("indistinguishable", "tr")).toContain("Yıllık maliyeti en düşük olan SEQ-2, ama SEQ-1 ile ayırt edilemiyor.");
  });

  it("shows enough digits to tell what is required from what is reached", () => {
    expect(reasons("infeasible", "SEQ-1")).toEqual(["The product of pentane can reach a purity of at most 0.97999, but 0.98000 is required."]);
  });

  it("converts figures to the units of the user", () => {
    expect(reasons("halted", "SEQ-1")[0]).toMatch(/^pentane and hexane form an azeotrope at 57\.35 °C and 5\.0000 bar\./);
    const own = texts("costlier");
    expect(figureValue(own, own.report.basis.find((f) => f.quantity === "steam_price")!)).toEqual({ text: "10", unit: "USD/GJ" });
    expect(figureValue(own, { quantity: "reboiler_duty", value: 1.2e6, unit: "W", source: 1 })).toEqual({ text: "1,200.00", unit: "kW" });
  });

  it("prints every case without a missing text, and every number with a source that is listed", async () => {
    for (const lang of ["en", "tr"]) {
      await i18n.changeLanguage(lang);
      for (const [name, report] of Object.entries(cases)) {
        const html = page(name, lang);
        expect(html).not.toMatch(/sequence_report\.|{{|undefined|NaN/);
        for (const c of report.candidates) expect(html).toContain(`${c.id}: `);
        for (const [, n] of html.matchAll(/ \[(\d+)\]/g)) expect(Number(n)).toBeLessThanOrEqual(report.sources.length);
        report.sources.forEach((s, k) => expect(html).toContain(`[${k + 1}] ${sourceText(texts(name, lang), s)}`));
      }
    }
  });

  it("marks invented data at the top and does not mark a calculated comparison", () => {
    expect(page("costlier")).toContain("</h1><p>Invented test data. None of these numbers is a result.</p>");
    const { model } = sequenceReport({ ...texts("generated"), report: { ...cases.generated, origin: "calculated", notes: [] } });
    expect(model.subtitle).toBeUndefined();
  });

  it("adds the numbers for which the sentence has no place", () => {
    expect(reasons("halted", "SEQ-1")[0]).toMatch(/ Mole fraction in the liquid, pentane: 0\.4000; Mole fraction in the liquid, hexane: 0\.6000\.$/);
    expect(page("costlier")).toContain("<td>Reboiler duty, T-1</td>");
  });

  it("names the costs of equipment and utilities, and what was entered", async () => {
    const own = texts("costlier");
    const name = (quantity: string) => quantityName(own, { quantity, value: 1, unit: "USD", source: 1 });
    expect(["kettle_reboiler", "lp_steam_cost", "lp_steam_price", "utility_cost", "mass_error"].map(name)).toEqual([
      "Kettle reboiler, installed cost", "Low-pressure steam, cost per year", "Low-pressure steam, price", "Heating and cooling per year", "Error of the mass balance"]);
    expect(figureText(own, { quantity: "relative_uncertainty", value: 0.05, unit: "1", source: 1 })).toBe("5%");
    expect(figureText(own, { quantity: "column_diameter", value: 1.8851, unit: "m", source: 1 })).toBe("1.885 m");
    expect(figureText(own, { quantity: "mass_error", value: 1.348e-16, unit: "1", source: 1 })).toBe("1.3e-16");
    expect(sourceText(own, { kind: "input", ref: "cost_and_search.operating_hours" })).toBe("Input: Operating hours");
    expect(sourceText(own, { kind: "input", ref: "problem.targets.purity" })).toBe("Input: Purity");
    await i18n.changeLanguage("tr");
    expect(name("fixed_tube_sheet")).toBe("Gövde-borulu eşanjör, kurulu maliyet");
  });

  it("falls back to readable words for a code without a text of its own", () => {
    const own = texts("costlier");
    const line = (issue: string) => lineText(own, { code: "shortcut_failed", params: { unit: "T-1", issue }, figures: [] }, "reasons");
    expect(line("some_new_code")).toBe("Kept, because the shortcut method gave no estimate at T-1: some new code.");
    expect(line("hx_geometry_not_converged")).toBe("Kept, because the shortcut method gave no estimate at T-1: the shell-and-tube rating did not converge. Check the geometry and the flows.");
    expect(line("keys_not_volatile")).toBe("Kept, because the shortcut method gave no estimate at T-1: the light key is not more volatile than the heavy key.");
    expect(line("network_not_converged")).toContain("network not converged"); // its message needs a number that the reason does not have
  });

  it("calls a sequence by the name that a screen gives it", () => {
    const own = { ...texts("indistinguishable"), sequence: (id: string) => `<${id}>` };
    expect(lineText(own, own.report.notes[1], "notes")).toBe("<SEQ-2> has the lowest annual cost, but cannot be distinguished from <SEQ-1>.");
  });

  it("is a Word file too", async () => {
    const { model, parts } = sequenceReport(texts("costlier"));
    expect((await reportDocx(model, parts)).size).toBeGreaterThan(1000);
  });
});
