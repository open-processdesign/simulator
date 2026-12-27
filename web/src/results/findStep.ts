import type { Trace } from "@/state/RunProvider";

/** Where the steps of a result can stand; the first place that has the step wins. */
export interface StepSource {
  label: string;
  trace?: Trace;
  /** Start of the key of the step, where another name or a table holds the number. */
  step?: string;
}

/** One result: its name in the steps, its value as the engine gave it, and where to look (T1410). */
export interface Asked {
  /** Tells the results of one button apart, such as the streams of a row. */
  id: string;
  label: string;
  name: string;
  value?: number;
  sources: StepSource[];
  /** The user typed this number. */
  entered?: boolean;
  /** Its steps come with a run and are not in the file. */
  needsRun?: boolean;
}

const same = (a: number, b: number) => Math.abs(a - b) <= 1e-9 * Math.max(Math.abs(a), Math.abs(b));

/**
 * Index of the step that gives the number. A step ends with what it gives, so a step that ends with the name comes
 * before one that only uses it. A step with the same name and another number (an earlier trial) is never shown.
 */
function stepIndex(trace: Trace, step: string | undefined, { name, value }: Asked): number {
  if (step) return trace.steps.findIndex((s) => s.key === step || s.key.startsWith(`${step}_`));
  const holds = trace.steps.map(({ values = {} }) => name in values && (value === undefined || same(values[name].value, value)));
  const gives = holds.map((held, k) => held && Object.keys(trace.steps[k].values!).at(-1) === name).lastIndexOf(true);
  return gives >= 0 ? gives : holds.indexOf(true);
}

/** The step of a result, or undefined when no source has one. */
export function findStep(asked: Asked) {
  for (const source of asked.sources) {
    const index = source.trace ? stepIndex(source.trace, source.step, asked) : -1;
    if (index >= 0) return { source, trace: source.trace!, index };
  }
}
