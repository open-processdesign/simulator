import { describe, expect, it } from "vitest";
import { en, tr } from "@/i18n/locales";
import { METHODS } from "@/thermo/methods";
import { LIMIT_REFERENCES, stepNotes, unusedRules } from "./stepLimits";
import { TRACE_STEPS } from "./traceCatalog";

describe("range of use and other ways of the steps (T1411)", () => {
  const notes = Object.keys(TRACE_STEPS).map((key) => [key, stepNotes(key)] as const);

  it("says something about every step of the catalogue, and nothing about steps that do not exist", () => {
    expect(notes.filter(([, n]) => !n).map(([key]) => key)).toEqual([]);
    expect(unusedRules()).toEqual([]);
  });

  it("has every limit, other way and source in both languages, and no text that is never shown", () => {
    const used = { limits: new Set(notes.flatMap(([, n]) => n!.limits)), others: new Set(notes.flatMap(([, n]) => n!.others)) };
    for (const locale of [en, tr]) {
      const trace = (locale as unknown as { trace: Record<string, Record<string, string>> }).trace;
      expect(Object.keys(trace.limits).sort()).toEqual([...used.limits].sort());
      expect(Object.keys(trace.others).sort()).toEqual([...used.others].sort());
      const codes = new Set(METHODS.flatMap((m) => m.limits.map((l) => l.code)));
      expect(Object.keys(trace.method_limits).sort()).toEqual([...codes].sort());
      for (const [limit, reference] of Object.entries(LIMIT_REFERENCES)) {
        expect(trace.limits[limit], limit).toBeTruthy();
        expect(trace.refs[reference], reference).toBeTruthy();
      }
    }
  });

  it("does not call a step exact that has a limit", () => {
    expect(notes.filter(([, n]) => n!.exact && (n!.limits.length > 0 || n!.method)).map(([key]) => key)).toEqual([]);
  });
});
