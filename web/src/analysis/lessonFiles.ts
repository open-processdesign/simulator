import { useTranslation } from "react-i18next";
import type { Flowsheet, Quantity } from "@/opd/types";
import type { RunResults } from "@/state/RunProvider";
import { useUnits } from "@/units/UnitSetProvider";

export type Direction = "increase" | "same" | "decrease";
type Text = { en: string; tr: string };
interface Item { kind: "unit" | "stream"; id: string; name: string; component?: string }
export interface LessonStep { change: Item & { value: number; unit: string }; watch: Item; question: Text; answer: Direction; explain: Text }
export interface Lesson { id: string; order: number; example: string; title: Text; goal: Text; steps: LessonStep[] }

/** Lessons from the repository's `lessons/` folder, bundled at build time. */
export const LESSONS = Object.values(import.meta.glob("../../../lessons/*.lesson.json", { eager: true, import: "default" }) as Record<string, Lesson>)
  .sort((a, b) => a.order - b.order);

/** An exercise with its hand solution (T1031); `value` is the hand result in SI units, `watch` the same quantity in the engine. */
export interface Problem {
  id: string; order: number; title: Text; statement: Text; note: Text; flowsheet: Flowsheet;
  steps: { text: Text; equation: string; value?: number; watch?: Item }[];
}
export const PROBLEMS = Object.values(import.meta.glob("../../../lessons/*.problem.json", { eager: true, import: "default" }) as Record<string, Problem>)
  .sort((a, b) => a.order - b.order);

/** Name and value of a result as the student reads them. */
export function useItemText(doc: Flowsheet) {
  const { t, i18n } = useTranslation();
  const units = useUnits();
  const number = (name: string, v: number) => {
    const unit = units.unit(name);
    return units.toDisplay(name, v).toLocaleString(i18n.resolvedLanguage, { maximumSignificantDigits: 4 }) + (unit === "–" ? "" : ` ${unit}`);
  };
  const label = (item: Item) => {
    const component = doc.components.find((c) => c.id === item.component)?.name;
    const quantity = item.name.startsWith("extent_") ? t("flowsheet.extent_n", { n: item.name.slice(7) })
      : item.name.startsWith("split_") ? t("flowsheet.split_to", { port: t(`flowsheet.ports.${item.name.slice(6)}`) })
      : component ? t("analysis.phase.fraction", { name: component }) : t(`flowsheet.specs.${item.name}`);
    return `${item.id} · ${quantity}`;
  };
  return { number, label };
}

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
