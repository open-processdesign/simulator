import { expect, it } from "vitest";
import en from "../../locales/en.json";
import tr from "../../locales/tr.json";
import { GROUPS } from "./AnalysisPage";

it("has a title and an introduction for every tool and a name for every group, in both languages", () => {
  for (const locale of [en, tr]) {
    const texts = locale.analysis as unknown as Record<string, Record<string, string> | undefined>;
    for (const { key, tools } of GROUPS) {
      expect(texts.groups?.[key], key).toBeTruthy();
      for (const tool of Object.keys(tools)) {
        expect(texts[tool]?.title, tool).toBeTruthy();
        expect(texts[tool]?.intro, tool).toBeTruthy();
      }
    }
  }
});
