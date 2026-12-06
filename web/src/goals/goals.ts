/**
 * Suggested design goals (T102): validated example flowsheets presented as a goal, the
 * specifications that carry it and what to check in the results. Texts are in
 * `web/locales` under `goals.items.<id>`; spec values are read live from the document,
 * never written here. Reference numbers in the checks come from docs/VALIDATION.md.
 */
import { EXAMPLES } from "@/examples";
import type { Flowsheet } from "@/opd/types";

/** A key specification: a unit spec, or the conversion of the n-th reaction of a reactor. */
export type GoalSpec = { unit: string; spec: string } | { unit: string; reaction: number };

export interface DesignGoal {
  id: string;
  file: string; // example in examples/
  specs: GoalSpec[];
}

export const GOALS: DesignGoal[] = [
  {
    id: "binary_distillation",
    file: "benzene-toluene-column.opd.json",
    specs: [
      { unit: "T-1", spec: "lk_recovery" },
      { unit: "T-1", spec: "hk_recovery" },
      { unit: "T-1", spec: "reflux_ratio_factor" },
      { unit: "T-1", spec: "pressure" },
    ],
  },
  {
    id: "hda",
    file: "hda-benzene-plant-template.opd.json",
    specs: [
      { unit: "H-101", spec: "temperature" },
      { unit: "R-101", reaction: 0 },
      { unit: "SP-101", spec: "split_out1" },
      { unit: "T-101", spec: "lk_recovery" },
      { unit: "T-101", spec: "reflux_ratio_factor" },
    ],
  },
  {
    id: "cumene",
    file: "cumene-unit-800-validation.opd.json",
    specs: [
      { unit: "R-801", spec: "temperature" },
      { unit: "R-801", reaction: 0 },
      { unit: "R-801", reaction: 1 },
      { unit: "V-802", spec: "pressure" },
    ],
  },
  {
    id: "dme",
    file: "dme-unit-200-validation.opd.json",
    specs: [
      { unit: "R-101", reaction: 0 },
      { unit: "R-101", spec: "duty" },
      { unit: "E-102", spec: "temperature" },
      { unit: "V-1", spec: "pressure" },
    ],
  },
];

export function goalDocument(goal: DesignGoal): Flowsheet {
  const ex = EXAMPLES.find((e) => e.file === goal.file);
  if (!ex) throw new Error(`example ${goal.file} missing`);
  return structuredClone(ex.doc);
}

/** The goal whose example this document was opened from (matched by process name). */
export function goalFor(doc: Flowsheet): DesignGoal | undefined {
  return GOALS.find((g) => EXAMPLES.find((e) => e.file === g.file)?.doc.name === doc.name);
}

/** SI value of a key specification in the document, if set. */
export function specValue(doc: Flowsheet, s: GoalSpec): number | undefined {
  const unit = doc.units.find((u) => u.id === s.unit);
  if (!unit) return undefined;
  if ("spec" in s) return unit.specs?.[s.spec]?.value;
  const reactions = unit.options?.reactions as { conversion?: number }[] | undefined;
  return reactions?.[s.reaction]?.conversion;
}
