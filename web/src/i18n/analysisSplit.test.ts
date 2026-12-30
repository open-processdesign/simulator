import { describe, expect, it } from "vitest";
import { outsideAnalysis, sharedAnalysisKeys, splitAnalysis } from "./analysisSplit";
import { flat } from "./check";
import { LANGUAGES } from "./languages";
import { LOCALES } from "./locales";

describe("Analysis catalog split (T1576)", () => {
  const shared = sharedAnalysisKeys(LOCALES.en, outsideAnalysis("src"));

  it.each(LANGUAGES)("%s preserves the original catalog with disjoint startup and Analysis keys", (language) => {
    const all = LOCALES[language];
    const { start, later } = splitAnalysis(all, shared);
    const early = flat(start), late = flat(later);
    expect(Object.keys(late).every((key) => key.startsWith("analysis.") && !(key in early))).toBe(true);
    expect({ ...early, ...late }).toEqual(flat(all));
    for (const key of ["analysis.groups.study", "analysis.sensitivity.title", "analysis.costs.names.centrifugal_pump",
      "analysis.material_schedule.title", "analysis.diagnostics.tolerance", "analysis.idle", "analysis.air_cooler.help"]) {
      expect(early[key], key).toBeDefined();
    }
    expect(late["analysis.vessel.intro"]).toBeDefined();
  });

  it("keeps indirect literals, concatenated families and template suffixes and requires them to exist", () => {
    const all = { analysis: { vessel: { title: "Vessel", intro: "Introduction" }, groups: { one: "Group" }, count_other: "{{count}}" } };
    const source = 'const labels = ["analysis.count"]; t(`analysis.${section}.title`); t("analysis.groups." + group);';
    const keys = sharedAnalysisKeys(all, [["example.tsx", source]]);
    expect([...keys]).toEqual(["analysis.count_other", "analysis.vessel.title", "analysis.groups.one"]);
    expect(() => sharedAnalysisKeys(all, [["example.tsx", 't("analysis.vessel.typo");']])).toThrow("analysis.vessel.typo");
    const { start } = splitAnalysis({ analysis: { ...all.analysis, count_few: "{{count}}" } }, keys);
    expect(start.analysis).toHaveProperty("count_few");
  });
});
