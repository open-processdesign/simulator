import { readFileSync } from "node:fs";
import { expect, it } from "vitest";
import { en, tr } from "@/i18n/locales";

it("has words in both languages for every step that the engine reports while it starts", () => {
  const source = ["bootstrap", "engine.worker"].map((name) => readFileSync(`src/engine/${name}.ts`, "utf8")).join("\n");
  const steps = [...source.matchAll(/step(?:\(|: )"([^"]+)"/g)].map((m) => m[1].toLowerCase().replace(/[^a-z]+/g, "_"));
  expect(steps.length).toBeGreaterThan(5);
  for (const locale of [en, tr]) for (const step of steps) expect((locale.engine.steps as Record<string, string>)[step], step).toBeTruthy();
});
