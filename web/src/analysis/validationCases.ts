import { EXAMPLES } from "@/examples";

type Text = { en: string; tr: string };
/** What the view needs of a case; the rest of the file goes to the engine as it is. */
export interface ValidationCase {
  id: string; order: number; group: string; title: Text; note?: Text; example?: string; calculation?: string;
  source: { kind: "experiment" | "simulator" | "textbook" | "standard"; text: string; url?: string; data?: string };
}

/** Benchmark cases from the repository's `validation/` folder, bundled at build time. */
export const CASES = Object.values(import.meta.glob("../../../validation/*.case.json", { eager: true, import: "default" }) as Record<string, ValidationCase>)
  .sort((a, b) => a.order - b.order);

export const exampleOf = (c: ValidationCase) => EXAMPLES.find((e) => e.file === c.example)?.doc ?? null;
/** Measured phase equilibria, which the engine can compare with any property method (T1422). */
export const MEASURED = CASES.filter((c) => c.group === "vle" && c.source.kind === "experiment");
