import { beforeEach, describe, expect, it } from "vitest";
import i18n from "@/i18n";
import { conversion, KIND_NAMES, kindOf, type Kind } from "@/units/units";
import { methodReport, type MethodReport } from "./methods";
import fixture from "./methods.fixture.json";
import type { Units } from "./model";
import { reportDocx, reportHtml } from "./render";

// Answers of the engine for a flash of acetone and methanol with NRTL, Wilson, Peng–Robinson and Raoult's law.
const report = fixture as unknown as MethodReport;
const of = (n: string) => conversion((KIND_NAMES as string[]).includes(n) ? (n as Kind) : kindOf(n), "METRIC"); // as in useUnits
const metric: Units = { unit: (n) => of(n).unit, digits: (n) => of(n).digits, toDisplay: (n, v) => of(n).toDisplay(v) };
const page = (lang = "en", r = report) => {
  const { model, parts } = methodReport(r, i18n.t, metric, lang, new Date("2026-12-27T12:00:00Z"));
  return reportHtml(model, parts, lang);
};
const text = (html: string) => { const body = new DOMParser().parseFromString(html, "text/html").body; return body.textContent!.replace(/\s+/g, " "); };

describe("report of a comparison of property methods (T1422)", () => {
  beforeEach(async () => { await i18n.changeLanguage("en"); });

  it("holds the solutions, where they part, costs, what depends on the method, and the measurements", () => {
    const body = text(page());
    for (const title of ["Solutions", "Where the methods part", "What the difference costs", "What depends on the method", "Compared with measurements"]) expect(body).toContain(title);
    expect(body).toContain("The two methods part at F-1.");
    expect(body).toContain("No size or no utility for F-1");
    expect(body).toContain("Whether the flowsheet can be solved depends on the method too. No solution with: Soave–Redlich–Kwong.");
    expect(body).toContain("Fluid Phase Equilib. 383 (2014)");
    expect(body).not.toMatch(/\b(method_\w+|analysis|flowsheet|thermo)\.[a-z_]+/); // no key of a missing text
    expect(body).not.toMatch(/undefined|NaN|null/);
  });

  it("orders by accuracy only methods whose measurements are independent, and names them", () => {
    const body = text(page());
    const lines = body.match(/From the smallest mean error[^:]*: [^.]*?(?=From|The errors)/g)!;
    expect(lines).toHaveLength(2);
    expect(lines[0]).toContain("boiling temperature");
    expect(lines[0]).toContain("Peng–Robinson, Ideal (Raoult's law)");
    expect(lines.join()).not.toMatch(/NRTL|Wilson/); // it is not known whether these points took part in their parameters
    const nrtl = report.accuracy as Exclude<MethodReport["accuracy"], string | undefined>;
    expect(nrtl.cases[0].methods[0].independence).toBe("unknown");
  });

  it("says so when nothing was measured, and keeps the error of the engine", () => {
    const body = text(page("en", { ...report, accuracy: { ok: true, issues: [], cases: [] }, decisions: "stopped" }));
    expect(body).toContain("No published measurement in this app covers an equilibrium of this flowsheet.");
    expect(body).not.toContain("From the smallest mean error");
    expect(body).toContain("stopped");
  });

  it("speaks Turkish and makes a Word file", async () => {
    await i18n.changeLanguage("tr");
    const body = text(page("tr"));
    expect(body).toContain("Özellik yöntemlerinin karşılaştırması");
    expect(body).toContain("İki yöntem F-1 ünitesinde ayrılıyor.");
    const { model, parts } = methodReport(report, i18n.t, metric, "tr");
    expect((await reportDocx(model, parts)).size).toBeGreaterThan(5000);
  });
});
