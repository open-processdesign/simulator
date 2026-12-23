import type { Flowsheet, Quantity } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";

export type Direction = "increase" | "same" | "decrease";
type Text = { en: string; tr: string };
interface Item { kind: "unit" | "stream"; id: string; name: string; component?: string }
export interface LessonStep { change: Item & { value: number; unit: string }; watch: Item; question: Text; answer: Direction; explain: Text }
export interface Lesson { id: string; order: number; example: string; title: Text; goal: Text; steps: LessonStep[] }

/** Lessons from the repository's `lessons/` folder, bundled at build time. */
export const LESSONS = Object.values(import.meta.glob("../../../lessons/*.lesson.json", { eager: true, import: "default" }) as Record<string, Lesson>)
  .sort((a, b) => a.order - b.order);

/** A copy of the flowsheet with one input changed. */
export function applyChange(doc: Flowsheet, change: LessonStep["change"]): Flowsheet {
  const copy = structuredClone(doc);
  const block = (change.kind === "unit" ? copy.units.find((u) => u.id === change.id)!.specs : copy.streams.find((s) => s.id === change.id)!.state) as Record<string, Quantity>;
  block[change.name] = { value: change.value, unit: change.unit };
  return copy;
}

/** The result a step looks at. */
export function read(results: RunResults, watch: Item): number {
  if (watch.kind === "unit") return results.units[watch.id][watch.name].value;
  const stream = results.streams[watch.id];
  return watch.component ? stream.mole_fractions![watch.component] : (stream as unknown as Record<string, Quantity>)[watch.name].value;
}
